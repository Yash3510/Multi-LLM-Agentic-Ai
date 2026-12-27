import hashlib
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.common import new_id
from fource.db import Database
from fource.identity import User
from fource.jobs import Job, JobState, Worker
from fource.knowledge import (
    Classification,
    Document,
    DocumentPage,
    DocumentState,
    Limits,
    PageSource,
    Reader,
    Scan,
    ScanResult,
    add_document,
    create_collection,
    knowledge_jobs,
)
from fource.ledger import Entry, read_entries
from fource.storage import Storage

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
DATA = b"Line 3 stopped at 04:10.\r\n\r\nRestarted at 04:25.\r\n"
TEXT = "Line 3 stopped at 04:10.\n\nRestarted at 04:25."
CLEAN = Scan(ScanResult.CLEAN, None, "ClamAV 1.5.5/1")
LIMITS = Limits(max_pages=10, parse_seconds=60, scan_seconds=90)


@dataclass
class StubScanner:
    """Says what the test tells it to, and keeps the bytes it was given."""

    says: Scan | Exception = CLEAN
    name: str = "stub"
    seen: bytes = b""

    async def scan(self, path: Path) -> Scan:
        self.seen = path.read_bytes()
        if isinstance(self.says, Exception):
            raise self.says
        return self.says

    async def ping(self) -> bool:
        return True


async def upload(database: Database, storage: Storage, org_id: uuid.UUID, data: bytes) -> Document:
    owner = new_id()

    async def chunks() -> AsyncIterator[bytes]:
        yield data

    async with database.org_session(org_id) as session:
        session.add(User(id=owner, email=f"{owner.hex}@example.com", password_hash="x"))
        await session.flush()
        collection = await create_collection(
            session,
            name="Handbooks",
            description="",
            classification=Classification.INTERNAL,
            owner=owner,
        )
        added = await add_document(
            session,
            storage,
            collection,
            chunks(),
            name="notes.txt",
            kind="txt",
            max_bytes=1_000_000,
            actor=owner,
        )
    return added.document


async def work(
    database: Database,
    storage: Storage,
    scanner: StubScanner | None = None,
    reader: Reader | None = None,
) -> None:
    jobs = knowledge_jobs(
        database, storage, scanner or StubScanner(), reader or Reader(LIMITS), LIMITS
    )
    await Worker(database, jobs).run_once()


async def rows[Row](database: Database, org_id: uuid.UUID, model: type[Row]) -> list[Row]:
    async with database.org_session(org_id) as session:
        return list(await session.scalars(select(model)))


async def ingest_job(database: Database, org_id: uuid.UUID) -> Job:
    [job] = [job for job in await rows(database, org_id, Job) if job.kind == "knowledge.ingest"]
    return job


async def parse_entries(database: Database, org_id: uuid.UUID) -> list[Entry]:
    async with database.org_session(org_id) as session:
        found = [entry async for entry in read_entries(session)]
    return [entry for entry in found if entry.type == "knowledge.document.parse"]


async def test_a_text_document_is_scanned_read_and_parsed(orgs: Orgs, storage: Storage) -> None:
    database, org_id, _ = orgs
    added = await upload(database, storage, org_id, DATA)
    async with database.org_session(org_id) as session:  # what an earlier read might leave
        stale = DocumentPage(document_id=added.id, number=1, width=0, height=0)
        stale.source, stale.text, stale.blocks = PageSource.TEXT, "stale", []
        session.add(stale)
    scanner = StubScanner()
    await work(database, storage, scanner)

    assert scanner.seen == DATA
    assert (await ingest_job(database, org_id)).state == JobState.DONE
    [document] = await rows(database, org_id, Document)
    text_sha256 = hashlib.sha256(TEXT.encode()).hexdigest()
    assert (document.state, document.reason_code) == (DocumentState.PARSED, None)
    assert (document.scan, document.scanner_version) == ("clean", "ClamAV 1.5.5/1")
    assert (document.reader, document.page_count, document.ocr_pages) == ("4ce-text", 1, 0)
    assert document.text_sha256 == text_sha256
    assert document.reader_version and document.parsed_at
    [page] = await rows(database, org_id, DocumentPage)
    assert (page.number, page.source, page.text) == (1, "text", TEXT)
    assert [block["text"] for block in page.blocks] == TEXT.split("\n\n")

    [entry] = await parse_entries(database, org_id)
    assert entry.actor == f"user:{document.added_by}"
    assert (entry.inputs_sha256, entry.outputs_sha256) == (document.sha256, text_sha256)
    assert entry.refs == {
        "document": str(document.id),
        "outcome": "parsed",
        "reader": "4ce-text",
        "reader_version": document.reader_version,
        "pages": "1",
        "ocr_pages": "0",
        "scan": "clean",
        "scanner_version": "ClamAV 1.5.5/1",
    }
