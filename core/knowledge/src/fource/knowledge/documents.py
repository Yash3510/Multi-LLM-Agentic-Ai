"""Documents: a file added to a collection, stored and queued to be read (ADR-0049). Every
function runs in the caller's organisation session; the caller commits."""

import uuid
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass

from sqlalchemy import Select, and_, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import now
from fource.db import org_of
from fource.identity import User
from fource.jobs import Job, JobState, enqueue
from fource.knowledge.errors import (
    CollectionNotFound,
    DocumentNotFailed,
    DocumentNotFound,
    DocumentRefused,
    DuplicateDocument,
    InvalidFileName,
)
from fource.knowledge.kinds import KINDS, Kind
from fource.knowledge.models import Collection, Document, DocumentPage
from fource.knowledge.values import DocumentState, ReasonCode
from fource.ledger import EntryType, append, user_actor
from fource.storage import FileTooLarge, Storage, StoredFile

INGEST = "knowledge.ingest"
# What the file store takes as a name (`stored_files.name`).
FILE_NAME_LENGTH = 255
_EXHAUSTED = "Reading this file failed every time it was tried."
_MIB = 1024 * 1024
# What reading a document leaves in its row, all of it empty again for a retry.
_UNREAD = dict.fromkeys(
    (
        "reason_code",
        "reason",
        "scan",
        "scanner_version",
        "scan_signature",
        "reader",
        "reader_version",
        "page_count",
        "ocr_pages",
        "ocr_model",
        "text_sha256",
        "parsed_at",
    )
)


@dataclass(frozen=True)
class Added:
    document: Document
    duplicate: bool  # the collection already held this content


@dataclass(frozen=True)
class DocumentSummary:
    """A document as a list shows it."""

    document: Document
    name: str  # its file's name
    size: int
    added_by: str  # the person's display name
    # What a person is told, which the row can be behind on (`effective_state`).
    state: DocumentState
    reason_code: ReasonCode | None
    reason: str | None


def effective_state(
    document: Document, job_state: str | None
) -> tuple[DocumentState, ReasonCode | None, str | None]:
    """The document's state, reason code and reason as they are. Nothing is called when a
    job's attempts run out, so an unfinished document whose job has failed has failed too."""
    state = DocumentState(document.state)
    unfinished = state in (DocumentState.SCANNING, DocumentState.PARSING)
    if unfinished and job_state == JobState.FAILED:
        return DocumentState.FAILED, ReasonCode.RETRIES_EXHAUSTED, _EXHAUSTED
    code = None if document.reason_code is None else ReasonCode(document.reason_code)
    return state, code, document.reason


def file_name(name: str) -> str:
    """The name, if a document can have it. The file store would refuse it too, but with a
    ValueError, which would reach a person uploading as a server error."""
    if not 0 < len(name) <= FILE_NAME_LENGTH or not name.isprintable():
        raise InvalidFileName(f"A file name is 1 to {FILE_NAME_LENGTH} printable characters.")
    return name


def file_too_large(max_bytes: int) -> FileTooLarge:
    """The refusal of a file over the cap, naming the setting that raises it."""
    size = f"{max_bytes // _MIB} MiB" if max_bytes % _MIB == 0 else f"{max_bytes} bytes"
    return FileTooLarge(f"A document may be at most {size} (FOURCE_KNOWLEDGE_MAX_FILE_MB).")


async def _within(chunks: AsyncIterable[bytes], max_bytes: int) -> AsyncIterator[bytes]:
    """The chunks, stopped at the cap: the file store then discards what it had."""
    size = 0
    async for chunk in chunks:
        size += len(chunk)
        if size > max_bytes:
            raise file_too_large(max_bytes)
        yield chunk


async def add_document(
    session: AsyncSession,
    storage: Storage,
    collection: Collection,
    chunks: AsyncIterable[bytes],
    *,
    name: str,
    kind: Kind,
    max_bytes: int,
    actor: uuid.UUID,
) -> Added:
    """Stores the file, records the document as `scanning` and queues its ingest. Content the
    collection already holds is answered with that document, and the new copy is deleted. The
    caller has checked that `actor` may add to the collection."""
    if collection.org_id != org_of(session):
        raise CollectionNotFound("There is no such collection.")
    name = file_name(name)
    # The bytes go to the store before this transaction writes anything, so SQLite's write
    # lock isn't held while they arrive.
    stored = await storage.put(
        session,
        _within(chunks, max_bytes),
        name=name,
        content_type=KINDS[kind].content_type,
        actor=user_actor(actor),
    )
    held = await live_document(session, collection.id, stored.sha256)
    if held is None or await _given_up(session, held):
        document = Document(
            collection_id=collection.id,
            file_id=stored.id,
            kind=kind,
            sha256=stored.sha256,
            added_by=actor,
        )
        try:
            # An upload of the same content may have inserted since the look; the savepoint
            # keeps the stored file when the index refuses this row.
            async with session.begin_nested():
                session.add(document)
                await session.flush()
                await _record(session, document, file=stored.id, outcome="new", actor=actor)
        except IntegrityError:
            held = await live_document(session, collection.id, stored.sha256)
            if held is None:  # some other constraint
                raise
        else:
            await _queue_ingest(session, document, actor)
            return Added(document, duplicate=False)
    await storage.delete(session, stored.id, actor=user_actor(actor))
    await _record(session, held, file=stored.id, outcome="duplicate", actor=actor)
    return Added(held, duplicate=True)


async def _queue_ingest(session: AsyncSession, document: Document, actor: uuid.UUID) -> None:
    """Queues the reading of a document, which points at the job."""
    document.job_id = await enqueue(
        session,
        INGEST,
        {"document": str(document.id), "actor": str(actor)},
        key=f"{INGEST}:{document.id}",
    )
    await session.flush()


async def get_document(
    session: AsyncSession, collection_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    """A collection's document, unless it was removed. A route asks this before it acts, so
    an id is only reached through the collection whose guard has passed."""
    document = await session.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.org_id == org_of(session),
            Document.collection_id == collection_id,
            Document.removed_at.is_(None),
        )
    )
    if document is None:
        raise DocumentNotFound("There is no such document.")
    return document


async def retry_document(
    session: AsyncSession, document_id: uuid.UUID, *, actor: uuid.UUID
) -> Document:
    """Sends a failed document through ingest again, as `scanning` with no pages. The caller
    has checked that `actor` may manage its collection."""
    mine = (
        Document.id == document_id,
        Document.org_id == org_of(session),
        Document.removed_at.is_(None),
    )
    # A write that changes nothing comes first. It locks the row (on SQLite, the database), so
    # of two retries at once the second reads what the first left. populate_existing puts that
    # over a copy the session already holds from looking the document up.
    document = await session.scalar(
        update(Document)
        .where(*mine)
        .values(removed_at=None)
        .returning(Document)
        .execution_options(populate_existing=True)
    )
    if document is None:
        raise DocumentNotFound("There is no such document.")
    job_state = await session.scalar(
        select(Job.state).where(Job.id == document.job_id, Job.org_id == document.org_id)
    )
    state, code, _ = effective_state(document, job_state)
    if state != DocumentState.FAILED:
        raise DocumentNotFailed("Only a document that failed can be tried again.")
    if code == ReasonCode.REFUSED:
        raise DocumentRefused("The malware scan refused this file, so it was deleted.")
    try:
        # The savepoint keeps the session usable when the index refuses the row.
        async with session.begin_nested():
            await session.execute(
                update(Document).where(*mine).values(state=DocumentState.SCANNING, **_UNREAD)
            )
    except IntegrityError:
        if await live_document(session, document.collection_id, document.sha256) is None:
            raise  # some other constraint
        raise DuplicateDocument("The collection already holds this content.") from None
    await _delete_pages(session, document)
    await append(
        session,
        EntryType.KNOWLEDGE_DOCUMENT_RETRY,
        actor=user_actor(actor),
        refs={
            "collection": str(document.collection_id),
            "document": str(document.id),
            "reason_code": str(code),
        },
    )
    await _queue_ingest(session, document, actor)
    return document


async def remove_document(
    session: AsyncSession, storage: Storage, document_id: uuid.UUID, *, actor: uuid.UUID
) -> None:
    """Marks a document removed and deletes its pages and its file. The row stays, because
    ledger entries name it. The caller has checked that `actor` may manage its collection."""
    # The mark comes first and locks the row, so of two removals the second finds nothing, and
    # a job that records afterwards sees it. populate_existing, as in retry_document: whether
    # ingest refused the file since it was looked up is read from the row.
    document = await session.scalar(
        update(Document)
        .where(
            Document.id == document_id,
            Document.org_id == org_of(session),
            Document.removed_at.is_(None),
        )
        .values(removed_at=now(), removed_by=actor)
        .returning(Document)
        .execution_options(populate_existing=True)
    )
    if document is None:
        raise DocumentNotFound("There is no such document.")
    await _delete_pages(session, document)
    if document.reason_code != ReasonCode.REFUSED:  # ingest deleted a refused file
        await storage.delete(session, document.file_id, actor=user_actor(actor))
    await append(
        session,
        EntryType.KNOWLEDGE_DOCUMENT_REMOVE,
        actor=user_actor(actor),
        refs={
            "collection": str(document.collection_id),
            "document": str(document.id),
            "file": str(document.file_id),
        },
    )


async def _delete_pages(session: AsyncSession, document: Document) -> None:
    await session.execute(
        delete(DocumentPage).where(
            DocumentPage.document_id == document.id, DocumentPage.org_id == document.org_id
        )
    )


async def live_document(
    session: AsyncSession, collection_id: uuid.UUID, sha256: str
) -> Document | None:
    """The collection's document with this content that is neither removed nor failed."""
    return await session.scalar(
        select(Document).where(
            Document.org_id == org_of(session),
            Document.collection_id == collection_id,
            Document.sha256 == sha256,
            Document.removed_at.is_(None),
            Document.state != DocumentState.FAILED,
        )
    )


def _summaries(org_id: uuid.UUID) -> Select[Document, str, int, str, str]:
    return (
        select(Document, StoredFile.name, StoredFile.size, User.display_name, Job.state)
        .join(StoredFile, StoredFile.id == Document.file_id)
        .join(User, User.id == Document.added_by)
        .outerjoin(Job, and_(Job.id == Document.job_id, Job.org_id == Document.org_id))
        .where(Document.org_id == org_id, Document.removed_at.is_(None))
    )


def _summary(
    document: Document, name: str, size: int, added_by: str, job_state: str | None
) -> DocumentSummary:
    return DocumentSummary(document, name, size, added_by, *effective_state(document, job_state))


async def document_summary(session: AsyncSession, document_id: uuid.UUID) -> DocumentSummary:
    """A document that is there: what an upload has just answered with."""
    query = _summaries(org_of(session)).where(Document.id == document_id)
    return _summary(*(await session.execute(query)).one())


async def list_documents(session: AsyncSession, collection_id: uuid.UUID) -> list[DocumentSummary]:
    """A collection's documents, newest first. Removed ones are left out."""
    rows = await session.execute(
        _summaries(org_of(session))
        .where(Document.collection_id == collection_id)
        .order_by(Document.created_at.desc(), Document.id.desc())
    )
    return [_summary(*row) for row in rows]


async def _given_up(session: AsyncSession, document: Document) -> bool:
    """Whether the document's job has failed for good. Nothing tells the row, so it is marked
    here, or the index would refuse the same content for ever."""
    job_state = await session.scalar(
        select(Job.state).where(Job.id == document.job_id, Job.org_id == document.org_id)
    )
    state, code, reason = effective_state(document, job_state)
    if state != DocumentState.FAILED:
        return False
    document.state, document.reason_code, document.reason = state, code, reason
    await session.flush()
    return True


async def _record(
    session: AsyncSession, document: Document, *, file: uuid.UUID, outcome: str, actor: uuid.UUID
) -> None:
    """The `knowledge.document.add` entry: ids and the content's hash, never a name."""
    await append(
        session,
        EntryType.KNOWLEDGE_DOCUMENT_ADD,
        actor=user_actor(actor),
        inputs_sha256=document.sha256,
        refs={
            "collection": str(document.collection_id),
            "document": str(document.id),
            "file": str(file),
            "outcome": outcome,
        },
    )
