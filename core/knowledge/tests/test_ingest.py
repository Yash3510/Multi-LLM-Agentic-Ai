import hashlib
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select, update

from fource.common import new_id, now
from fource.db import Database
from fource.identity import User
from fource.jobs import Job, JobState, Worker
from fource.knowledge import (
    Classification,
    Document,
    DocumentPage,
    DocumentState,
    Failed,
    Kind,
    Limits,
    NoScanner,
    PageSource,
    Read,
    Reader,
    ReasonCode,
    Scan,
    ScanLimit,
    ScannerUnavailable,
    ScanResult,
    add_document,
    create_collection,
    ingest_handler,
    knowledge_jobs,
)
from fource.ledger import Entry, read_entries
from fource.storage import Storage, StoredFile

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


async def test_a_flagged_file_is_refused_and_its_bytes_deleted(
    orgs: Orgs, storage: Storage
) -> None:
    database, org_id, _ = orgs
    await upload(database, storage, org_id, DATA)
    flagged = Scan(ScanResult.FLAGGED, "Eicar-Test-Signature", "ClamAV 1.5.5/1")
    await work(database, storage, StubScanner(flagged))

    [document] = await rows(database, org_id, Document)
    assert (document.state, document.reason_code) == ("failed", "refused")
    assert (document.scan, document.scan_signature) == ("flagged", "Eicar-Test-Signature")
    [file] = await rows(database, org_id, StoredFile)
    assert file.deleted_at is not None
    assert "storage.erase" in [job.kind for job in await rows(database, org_id, Job)]
    assert await rows(database, org_id, DocumentPage) == []
    [entry] = await parse_entries(database, org_id)
    assert (entry.refs["outcome"], entry.refs["reason_code"]) == ("failed", "refused")
    # What was found is for an administrator: not in the ledger, the reason or the job.
    job = await ingest_job(database, org_id)
    assert job.state == JobState.DONE
    assert "Eicar" not in f"{document.reason}{entry.refs}{job.last_error}"


@pytest.mark.parametrize(
    ("data", "says", "code"),
    [
        (DATA, ScanLimit("The file is too large to be scanned whole."), ReasonCode.SCAN_LIMIT),
        (b"caf\xe9", CLEAN, ReasonCode.UNREADABLE),
        (b" \n\n", CLEAN, ReasonCode.NO_TEXT),
    ],
    ids=["over-the-scanner's-limits", "unreadable", "blank"],
)
async def test_what_no_retry_would_mend_fails_at_once(
    orgs: Orgs, storage: Storage, data: bytes, says: Scan | Exception, code: ReasonCode
) -> None:
    database, org_id, _ = orgs
    await upload(database, storage, org_id, data)
    await work(database, storage, StubScanner(says))

    assert (await ingest_job(database, org_id)).state == JobState.DONE
    [document] = await rows(database, org_id, Document)
    assert (document.state, document.reason_code) == ("failed", code)
    assert document.reason
    assert (document.parsed_at, document.text_sha256) == (None, None)
    [file] = await rows(database, org_id, StoredFile)
    assert file.deleted_at is None
    [entry] = await parse_entries(database, org_id)
    assert (entry.refs["reason_code"], entry.outputs_sha256) == (code, None)


async def test_a_scanner_fault_is_retried(orgs: Orgs, storage: Storage) -> None:
    database, org_id, _ = orgs
    await upload(database, storage, org_id, DATA)
    fault = ScannerUnavailable("The malware scanner gave no answer.")
    await work(database, storage, StubScanner(fault))

    job = await ingest_job(database, org_id)
    assert (job.state, job.attempts) == (JobState.QUEUED, 1)
    [document] = await rows(database, org_id, Document)
    assert (document.state, document.reason_code) == ("scanning", None)
    assert await parse_entries(database, org_id) == []


@pytest.mark.parametrize("when", ["removed", "finished", "removed-while-it-is-read"])
async def test_a_removed_or_finished_document_is_left_alone(
    orgs: Orgs, storage: Storage, when: str
) -> None:
    database, org_id, _ = orgs
    await upload(database, storage, org_id, DATA)

    async def change() -> None:
        values = {"state": "failed"} if when == "finished" else {"removed_at": now()}
        async with database.org_session(org_id) as session:
            await session.execute(update(Document).values(**values))

    class ChangedMidRead(Reader):
        async def read(self, path: Path, kind: Kind, out: Path) -> Read | Failed:
            await change()
            return await super().read(path, kind, out)

    mid_read = when == "removed-while-it-is-read"
    if not mid_read:
        await change()
    await work(database, storage, reader=ChangedMidRead(LIMITS) if mid_read else None)

    assert (await ingest_job(database, org_id)).state == JobState.DONE
    assert await rows(database, org_id, DocumentPage) == []
    assert await parse_entries(database, org_id) == []


async def test_the_lease_outlasts_the_scan_and_the_read(orgs: Orgs, storage: Storage) -> None:
    handler = ingest_handler(orgs[0], storage, NoScanner(), Reader(LIMITS), LIMITS)
    assert handler.lease == timedelta(seconds=90 + 60 + 120)
