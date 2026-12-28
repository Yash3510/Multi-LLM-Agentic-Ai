"""Ingest (ADR-0049): the job that scans an uploaded file, reads it and records what it held.
Pages with no text are left for OCR jobs, which then record the document.

Its reading and its interim writes are short organisation sessions of its own. The job's session
is written only at the end, so SQLite's write lock isn't held through the scan and the read, and
the outcome commits with the job."""

import uuid
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import Database
from fource.jobs import Handler, HeldJob
from fource.knowledge.contract import Page, ReaderResult
from fource.knowledge.documents import INGEST
from fource.knowledge.errors import ScanLimit
from fource.knowledge.kinds import Kind
from fource.knowledge.models import Document, DocumentPage
from fource.knowledge.ocr import OCR, OcrSetup, barred, ocr_handler, queue_ocr
from fource.knowledge.records import (
    SPARE_SECONDS,
    all_read,
    append_parse_entry,
    copy_file,
    failed,
)
from fource.knowledge.runner import Failed, Limits, Reader
from fource.knowledge.scanner import Scanner
from fource.knowledge.values import DocumentState, PageSource, ReasonCode, ScanResult
from fource.ledger import user_actor
from fource.storage import Storage

_UNFINISHED = (DocumentState.SCANNING, DocumentState.PARSING)
# What to record of a document: its columns' new values, and the pages read from it.
_Outcome = tuple[dict[str, object], Sequence[Page]]


def ingest_handler(
    database: Database,
    storage: Storage,
    scanner: Scanner,
    reader: Reader,
    limits: Limits,
    ocr: OcrSetup | None = None,
) -> Handler:
    """The worker's handler for `knowledge.ingest` jobs (payload: the document and the actor).
    A scanner or file store that can't answer raises, so the job is tried again."""

    async def examine(job: HeldJob, folder: Path) -> _Outcome | None:
        """What to record of the document, or None when there is nothing to."""
        mine = (
            Document.id == uuid.UUID(str(job.payload["document"])),
            Document.org_id == job.org_id,
            Document.removed_at.is_(None),
            Document.state.in_(_UNFINISHED),
        )
        copy = folder / "file"
        async with database.org_session(job.org_id) as session:
            document = await session.scalar(select(Document).where(*mine))
            if document is None:  # removed or finished
                return None
            await copy_file(storage, session, document.file_id, copy)
        try:
            scan = await scanner.scan(copy)
        except ScanLimit as error:
            return failed(ReasonCode.SCAN_LIMIT, error.message), ()
        # Cut to the columns' widths, which PostgreSQL holds to.
        scanned = {"scan": scan.result, "scanner_version": scan.version and scan.version[:200]}
        if scan.result == ScanResult.FLAGGED:
            reason = "The malware scan found a threat in this file, so it was deleted."
            found = {"scan_signature": scan.signature and scan.signature[:255]}
            return failed(ReasonCode.REFUSED, reason) | scanned | found, ()
        async with database.org_session(job.org_id) as session:
            parsing = update(Document).where(*mine).values(state=DocumentState.PARSING, **scanned)
            if (await session.execute(parsing.returning(Document.id))).first() is None:
                return None  # removed while it was scanned
        out = folder / "out"
        out.mkdir()
        read = await reader.read(copy, cast("Kind", document.kind), out)
        if isinstance(read, Failed):
            return failed(read.code, read.reason), ()
        return _parsed(read.result, ocr, limits.ocr_max_pages), read.result.pages

    async def run(session: AsyncSession, job: HeldJob) -> None:
        with TemporaryDirectory() as folder:
            found = await examine(job, Path(folder))
        if found is not None:
            await _record(session, storage, job, *found)

    # Past the lease another worker may start the job again.
    lease = timedelta(seconds=limits.scan_seconds + limits.parse_seconds + SPARE_SECONDS)
    return Handler(run, lease=lease)


def knowledge_jobs(
    database: Database,
    storage: Storage,
    scanner: Scanner,
    reader: Reader,
    limits: Limits,
    ocr: OcrSetup | None = None,
) -> dict[str, Handler]:
    """The handlers a worker needs for documents, by job kind. OCR jobs are handled with or
    without a model, so one queued before a model was unset still ends."""
    return {
        INGEST: ingest_handler(database, storage, scanner, reader, limits, ocr),
        OCR: ocr_handler(database, storage, reader, ocr, limits),
    }


def _page_text(page: Page) -> str:
    return "\n\n".join(block.text for block in page.blocks)


def _parsed(result: ReaderResult, ocr: OcrSetup | None, cap: int) -> dict[str, object]:
    """A read's columns. With pages left for OCR the document stays `parsing`, unless they
    can't go to a model."""
    values: dict[str, object] = {
        "reader": result.reader,
        "reader_version": result.version,
        "page_count": len(result.pages),
    }
    if textless := sum(page.textless for page in result.pages):
        return values | (barred(ocr, textless, cap) or {})
    text = "\n\n".join(_page_text(page) for page in result.pages)
    return values | {"ocr_pages": 0} | all_read(text)


async def _record(
    session: AsyncSession,
    storage: Storage,
    job: HeldJob,
    values: dict[str, object],
    pages: Sequence[Page],
) -> None:
    """What came of the document, in the job's own session, so it commits with the job. The
    update comes first: it takes the write lock, and finds nothing once the document is
    removed, so a removal wins."""
    actor = user_actor(job.payload["actor"])
    document = await session.scalar(
        update(Document)
        .where(
            Document.id == uuid.UUID(str(job.payload["document"])),
            Document.org_id == job.org_id,
            Document.removed_at.is_(None),
        )
        .values(**values)
        .returning(Document)
    )
    if document is None:
        return
    await session.execute(
        delete(DocumentPage).where(
            DocumentPage.document_id == document.id, DocumentPage.org_id == job.org_id
        )
    )
    session.add_all(
        DocumentPage(
            document_id=document.id,
            number=page.number,
            width=page.width,
            height=page.height,
            source=PageSource.PENDING if page.textless else PageSource.TEXT,
            text="" if page.textless else _page_text(page),
            blocks=[]
            if page.textless
            else [block.model_dump(mode="json") for block in page.blocks],
        )
        for page in pages
    )
    if document.state == DocumentState.PARSING:  # pages wait for OCR, which records it
        first = min(page.number for page in pages if page.textless)
        await queue_ocr(session, document, first, job.payload)
        return
    if document.reason_code == ReasonCode.REFUSED:
        await storage.delete(session, document.file_id, actor=actor)
    await append_parse_entry(session, document, actor=actor)
