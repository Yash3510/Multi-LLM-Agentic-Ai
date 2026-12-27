"""Ingest (ADR-0049): the job that scans an uploaded file, reads it and records what it held.

Its reading and its interim writes are short organisation sessions of its own. The job's session
is written only at the end, so SQLite's write lock isn't held through the scan and the read, and
the outcome commits with the job."""

import uuid
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import anyio
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import Database
from fource.jobs import Handler, HeldJob
from fource.knowledge.documents import INGEST
from fource.knowledge.models import Document
from fource.knowledge.runner import Limits, Reader
from fource.knowledge.scanner import Scanner
from fource.knowledge.values import DocumentState
from fource.storage import Storage

_SPARE_SECONDS = 120  # to copy the file out and record what came of it
_UNFINISHED = (DocumentState.SCANNING, DocumentState.PARSING)


def ingest_handler(
    database: Database, storage: Storage, scanner: Scanner, reader: Reader, limits: Limits
) -> Handler:
    """The worker's handler for `knowledge.ingest` jobs (payload: the document and the actor).
    A scanner or file store that can't answer raises, so the job is tried again."""

    async def examine(job: HeldJob, folder: Path) -> None:
        """Copies the file out, scans it and moves the document on to being read."""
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
                return
            await _copy(storage, session, document.file_id, copy)
        scan = await scanner.scan(copy)
        # Cut to the columns' widths, which PostgreSQL holds to.
        scanned = {"scan": scan.result, "scanner_version": scan.version and scan.version[:200]}
        async with database.org_session(job.org_id) as session:
            parsing = update(Document).where(*mine).values(state=DocumentState.PARSING, **scanned)
            await session.execute(parsing)

    async def run(session: AsyncSession, job: HeldJob) -> None:
        with TemporaryDirectory() as folder:
            await examine(job, Path(folder))

    # Past the lease another worker may start the job again.
    lease = timedelta(seconds=limits.scan_seconds + limits.parse_seconds + _SPARE_SECONDS)
    return Handler(run, lease=lease)


def knowledge_jobs(
    database: Database, storage: Storage, scanner: Scanner, reader: Reader, limits: Limits
) -> dict[str, Handler]:
    """The handlers a worker needs for documents, by job kind."""
    return {INGEST: ingest_handler(database, storage, scanner, reader, limits)}


async def _copy(storage: Storage, session: AsyncSession, file_id: uuid.UUID, path: Path) -> None:
    """The stored file written out. The store checks its hash as the last bytes arrive."""
    async with storage.open(session, file_id) as chunks, await anyio.open_file(path, "wb") as file:
        async for chunk in chunks:
            await file.write(chunk)
