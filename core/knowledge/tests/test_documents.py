import hashlib
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import new_id, now
from fource.db import Database
from fource.identity import User
from fource.jobs import Job, JobState
from fource.knowledge import (
    Added,
    Classification,
    Collection,
    CollectionNotFound,
    Document,
    DocumentState,
    InvalidFileName,
    Kind,
    ReasonCode,
    add_document,
    create_collection,
    documents,
    list_collections,
    list_documents,
)
from fource.ledger import Entry, read_entries
from fource.storage import FileTooLarge, Storage, StoredFile

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
DATA = b"Line 3 stopped at 04:10 for a jam.\n" * 100
SHA256 = hashlib.sha256(DATA).hexdigest()


async def chunked(data: bytes, size: int = 1000) -> AsyncIterator[bytes]:
    for start in range(0, len(data), size):
        yield data[start : start + size]


async def a_collection(
    database: Database, org_id: uuid.UUID, name: str = "Handbooks"
) -> Collection:
    """A collection and the person who owns it."""
    owner = new_id()
    async with database.org_session(org_id) as session:
        session.add(User(id=owner, email=f"{owner.hex}@example.com", password_hash="x"))
        await session.flush()
        return await create_collection(
            session,
            name=name,
            description="",
            classification=Classification.INTERNAL,
            owner=owner,
        )


async def add(
    database: Database,
    storage: Storage,
    collection: Collection,
    data: bytes = DATA,
    *,
    name: str = "notes.txt",
    kind: Kind = "txt",
    max_bytes: int = 1_000_000,
) -> Added:
    async with database.org_session(collection.org_id) as session:
        return await add_document(
            session,
            storage,
            collection,
            chunked(data),
            name=name,
            kind=kind,
            max_bytes=max_bytes,
            actor=collection.owner_id,
        )


async def rows[Row](database: Database, org_id: uuid.UUID, model: type[Row]) -> list[Row]:
    async with database.org_session(org_id) as session:
        return list(await session.scalars(select(model)))


async def entries(database: Database, org_id: uuid.UUID) -> list[Entry]:
    """The ledger after the collection was made."""
    async with database.org_session(org_id) as session:
        found = [entry async for entry in read_entries(session)]
    return [entry for entry in found if entry.type != "knowledge.collection.create"]


async def nothing_was_kept(database: Database, org_id: uuid.UUID, files: Path) -> None:
    for model in (StoredFile, Document, Job):
        assert await rows(database, org_id, model) == []
    assert await entries(database, org_id) == []
    assert [path for path in files.rglob("*") if path.is_file()] == []


async def test_a_new_document_is_stored_scanning_and_queued(orgs: Orgs, storage: Storage) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    added = await add(database, storage, collection, name="Night shift.TXT")

    assert added.duplicate is False
    [document] = await rows(database, org_id, Document)
    assert document.id == added.document.id
    assert (document.collection_id, document.state) == (collection.id, DocumentState.SCANNING)
    assert (document.kind, document.sha256) == ("txt", SHA256)
    assert document.added_by == collection.owner_id

    [file] = await rows(database, org_id, StoredFile)
    assert (file.id, file.name, file.content_type) == (
        document.file_id,
        "Night shift.TXT",
        "text/plain",
    )

    [job] = await rows(database, org_id, Job)
    assert (job.id, job.kind, job.state) == (document.job_id, "knowledge.ingest", JobState.QUEUED)
    assert job.key == f"knowledge.ingest:{document.id}"
    assert job.payload == {"document": str(document.id), "actor": str(collection.owner_id)}

    written, recorded = await entries(database, org_id)
    assert written.type == "file.write"
    assert (recorded.type, recorded.actor) == (
        "knowledge.document.add",
        f"user:{collection.owner_id}",
    )
    assert recorded.inputs_sha256 == SHA256
    assert recorded.refs == {
        "collection": str(collection.id),
        "document": str(document.id),
        "file": str(document.file_id),
        "outcome": "new",
    }


async def test_over_the_knowledge_cap_nothing_is_recorded(
    orgs: Orgs, storage: Storage, tmp_path: Path
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    with pytest.raises(FileTooLarge, match="FOURCE_KNOWLEDGE_MAX_FILE_MB"):
        await add(database, storage, collection, max_bytes=len(DATA) - 1)
    await nothing_was_kept(database, org_id, tmp_path / "files")
    assert (await add(database, storage, collection, max_bytes=len(DATA))).duplicate is False


@pytest.mark.parametrize("name", ["", "shift\x00.txt", "shift\n.txt", "x" * 252 + ".txt"])
async def test_a_bad_name_is_refused_before_anything_is_stored(
    orgs: Orgs, storage: Storage, tmp_path: Path, name: str
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    with pytest.raises(InvalidFileName):
        await add(database, storage, collection, name=name)
    await nothing_was_kept(database, org_id, tmp_path / "files")


async def test_another_organisations_collection_takes_no_document(
    orgs: Orgs, storage: Storage, tmp_path: Path
) -> None:
    database, org_id, other_id = orgs
    theirs = await a_collection(database, other_id)
    with pytest.raises(CollectionNotFound):
        async with database.org_session(org_id) as session:
            await add_document(
                session,
                storage,
                theirs,
                chunked(DATA),
                name="notes.txt",
                kind="txt",
                max_bytes=1_000_000,
                actor=theirs.owner_id,
            )
    for found in (org_id, other_id):
        await nothing_was_kept(database, found, tmp_path / "files")


async def test_the_same_content_again_is_answered_with_the_first_document(
    orgs: Orgs, storage: Storage
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    first = (await add(database, storage, collection)).document
    again = await add(database, storage, collection, name="copy of notes.txt")

    assert (again.duplicate, again.document.id) == (True, first.id)
    assert [each.id for each in await rows(database, org_id, Document)] == [first.id]
    # The second copy is deleted again, its bytes left to the erase job.
    files = {file.id: file for file in await rows(database, org_id, StoredFile)}
    [copy] = [file for file in files.values() if file.id != first.file_id]
    assert copy.deleted_at is not None
    assert files[first.file_id].deleted_at is None
    jobs = sorted(job.kind for job in await rows(database, org_id, Job))
    assert jobs == ["knowledge.ingest", "storage.erase"]
    *_, written, deleted, recorded = await entries(database, org_id)
    assert (written.type, deleted.type) == ("file.write", "file.delete")
    assert (recorded.type, recorded.inputs_sha256) == ("knowledge.document.add", SHA256)
    assert recorded.refs == {
        "collection": str(collection.id),
        "document": str(first.id),
        "file": str(copy.id),
        "outcome": "duplicate",
    }
    # Another collection holds the same content as a document of its own.
    other = await a_collection(database, org_id, "Standards")
    assert (await add(database, storage, other)).duplicate is False


async def test_two_uploads_racing_end_with_one_document(
    orgs: Orgs, storage: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    rival = (await add(database, storage, collection)).document
    looks = 0

    async def missing_once(session: AsyncSession, collection_id: uuid.UUID, sha256: str) -> object:
        """The first look comes before the rival's row is there."""
        nonlocal looks
        looks += 1
        return None if looks == 1 else await look(session, collection_id, sha256)

    look = documents.live_document
    monkeypatch.setattr(documents, "live_document", missing_once)
    added = await add(database, storage, collection)

    assert (added.duplicate, added.document.id, looks) == (True, rival.id, 2)
    assert [each.id for each in await rows(database, org_id, Document)] == [rival.id]
    deleted = [file.id for file in await rows(database, org_id, StoredFile) if file.deleted_at]
    assert len(deleted) == 1 and deleted != [rival.file_id]
    outcomes = [
        entry.refs["outcome"]
        for entry in await entries(database, org_id)
        if entry.type == "knowledge.document.add"
    ]
    assert outcomes == ["new", "duplicate"]


async def test_another_clash_is_not_taken_for_a_duplicate(orgs: Orgs, storage: Storage) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    with pytest.raises(IntegrityError):  # nobody has this id
        async with database.org_session(org_id) as session:
            await add_document(
                session,
                storage,
                collection,
                chunked(DATA),
                name="notes.txt",
                kind="txt",
                max_bytes=1_000_000,
                actor=new_id(),
            )
    for model in (StoredFile, Document, Job):
        assert await rows(database, org_id, model) == []


@pytest.mark.parametrize("state", [DocumentState.SCANNING, DocumentState.PARSING])
async def test_content_whose_job_failed_for_good_can_be_added_again(
    orgs: Orgs, storage: Storage, state: DocumentState
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    first = (await add(database, storage, collection)).document
    async with database.org_session(org_id) as session:
        await session.execute(update(Document).values(state=state))
        await session.execute(update(Job).values(state=JobState.FAILED, finished_at=now()))
    again = await add(database, storage, collection)

    assert again.duplicate is False and again.document.id != first.id
    found = {each.id: each for each in await rows(database, org_id, Document)}
    assert found[first.id].state == DocumentState.FAILED
    assert found[first.id].reason_code == ReasonCode.RETRIES_EXHAUSTED
    assert found[first.id].reason
    assert found[again.document.id].state == DocumentState.SCANNING


@pytest.mark.parametrize("state", [DocumentState.SCANNING, DocumentState.PARSING])
async def test_a_document_whose_job_failed_for_good_shows_failed(
    orgs: Orgs, storage: Storage, state: DocumentState
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    await add(database, storage, collection)
    async with database.org_session(org_id) as session:
        await session.execute(update(Document).values(state=state))
        await session.execute(update(Job).values(state=JobState.FAILED, finished_at=now()))
    async with database.org_session(org_id) as session:
        [shown] = await list_documents(session, collection.id)
        [listed] = await list_collections(session)

    assert (shown.state, shown.reason_code) == ("failed", "retries_exhausted")
    assert shown.reason
    assert (listed.ingesting, listed.documents) == (0, 0)


@pytest.mark.parametrize(
    "gone", [{"removed_at": datetime(2026, 1, 1, tzinfo=UTC)}, {"state": DocumentState.FAILED}]
)
async def test_content_removed_or_failed_can_be_added_again(
    orgs: Orgs, storage: Storage, gone: dict[str, object]
) -> None:
    database, org_id, _ = orgs
    collection = await a_collection(database, org_id)
    await add(database, storage, collection)
    async with database.org_session(org_id) as session:
        await session.execute(update(Document).values(gone))
    assert (await add(database, storage, collection)).duplicate is False
    assert len(await rows(database, org_id, Document)) == 2


async def test_the_documents_are_listed_newest_first_without_removed_ones(
    orgs: Orgs, storage: Storage
) -> None:
    database, org_id, other_id = orgs
    collection = await a_collection(database, org_id)
    first = (await add(database, storage, collection)).document
    second = (await add(database, storage, collection, b"Plan.\n", name="plan.txt")).document
    removed = (await add(database, storage, collection, b"Old.\n", name="old.txt")).document
    async with database.org_session(org_id) as session:
        gone = update(Document).where(Document.id == removed.id)
        await session.execute(gone.values(removed_at=now()))
    async with database.org_session(org_id) as session:
        listed = await list_documents(session, collection.id)
    assert [(each.document.id, each.name, each.size) for each in listed] == [
        (second.id, "plan.txt", 6),
        (first.id, "notes.txt", len(DATA)),
    ]
    async with database.org_session(other_id) as session:
        assert await list_documents(session, collection.id) == []
