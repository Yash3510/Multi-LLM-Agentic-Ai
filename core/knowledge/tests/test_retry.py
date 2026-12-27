"""Retrying a failed document. Each runs through a real worker."""

import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import anyio
import pytest
from sqlalchemy import select, update

from fource.common import new_id
from fource.db import Database
from fource.identity import User
from fource.jobs import Job, JobState, Worker
from fource.knowledge import (
    Classification,
    Collection,
    Document,
    DocumentNotFailed,
    DocumentNotFound,
    DocumentPage,
    DocumentRefused,
    DuplicateDocument,
    Limits,
    NoScanner,
    Reader,
    Scan,
    Scanner,
    ScanResult,
    add_document,
    create_collection,
    knowledge_jobs,
    retry_document,
)
from fource.ledger import Entry, read_entries
from fource.storage import Storage

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
BLANK = b" \n\n"  # read, and then failed: no_text
LIMITS = Limits(max_pages=10, parse_seconds=60, scan_seconds=90)


class Flags(NoScanner):
    async def scan(self, path: Path) -> Scan:
        return Scan(ScanResult.FLAGGED, "Eicar-Test-Signature", None)


async def a_collection(orgs: Orgs) -> tuple[Collection, uuid.UUID]:
    """A collection of the first organisation, and its owner."""
    database, org_id, _ = orgs
    owner = new_id()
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
    return collection, owner


async def add(
    orgs: Orgs, storage: Storage, collection: Collection, data: bytes = BLANK
) -> Document:
    async def chunks() -> AsyncIterator[bytes]:
        yield data

    async with orgs[0].org_session(orgs[1]) as session:
        added = await add_document(
            session,
            storage,
            collection,
            chunks(),
            name="notes.txt",
            kind="txt",
            max_bytes=1_000_000,
            actor=collection.owner_id,
        )
    return added.document


async def work(orgs: Orgs, storage: Storage, scanner: Scanner | None = None) -> None:
    jobs = knowledge_jobs(orgs[0], storage, scanner or NoScanner(), Reader(LIMITS), LIMITS)
    await Worker(orgs[0], jobs).run_once()


async def retry(orgs: Orgs, document_id: uuid.UUID, actor: uuid.UUID) -> None:
    async with orgs[0].org_session(orgs[1]) as session:
        await retry_document(session, document_id, actor=actor)


async def rows[Row](orgs: Orgs, model: type[Row]) -> list[Row]:
    async with orgs[0].org_session(orgs[1]) as session:
        return list(await session.scalars(select(model)))


async def entries(orgs: Orgs, kind: str) -> list[Entry]:
    async with orgs[0].org_session(orgs[1]) as session:
        return [entry async for entry in read_entries(session) if entry.type == kind]


async def test_a_failed_document_is_queued_to_be_read_again(orgs: Orgs, storage: Storage) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    await work(orgs, storage)
    assert len(await rows(orgs, DocumentPage)) == 1
    await retry(orgs, added.id, owner)

    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code, document.reason) == ("scanning", None, None)
    assert (document.scan, document.reader, document.page_count) == (None, None, None)
    assert await rows(orgs, DocumentPage) == []
    [job] = [job for job in await rows(orgs, Job) if job.id == document.job_id]
    assert (job.state, job.key) == (JobState.QUEUED, f"knowledge.ingest:{added.id}")
    assert job.payload == {"document": str(added.id), "actor": str(owner)}
    [entry] = await entries(orgs, "knowledge.document.retry")
    assert (entry.actor, entry.inputs_sha256) == (f"user:{owner}", None)
    assert entry.refs == {
        "collection": str(collection.id),
        "document": str(added.id),
        "reason_code": "no_text",
    }


async def test_a_document_whose_job_failed_for_good_can_be_retried(
    orgs: Orgs, storage: Storage
) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    async with orgs[0].org_session(orgs[1]) as session:  # the attempts ran out part way
        await session.execute(update(Job).values(state=JobState.FAILED))
        await session.execute(update(Document).values(state="parsing"))
    await retry(orgs, added.id, owner)

    [document] = await rows(orgs, Document)
    assert document.state == "scanning"
    states = sorted(job.state for job in await rows(orgs, Job))
    assert states == [JobState.FAILED, JobState.QUEUED]
    [entry] = await entries(orgs, "knowledge.document.retry")
    assert entry.refs["reason_code"] == "retries_exhausted"


@pytest.mark.parametrize(
    ("why", "error"),
    [
        ("unfinished", DocumentNotFailed),
        ("flagged", DocumentRefused),
        ("held-again", DuplicateDocument),
        ("unknown", DocumentNotFound),
    ],
)
async def test_what_cannot_be_retried(
    orgs: Orgs, storage: Storage, why: str, error: type[Exception]
) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    if why != "unfinished":
        await work(orgs, storage, Flags() if why == "flagged" else None)
    if why == "held-again":  # a failed document doesn't count, so the content goes in again
        await add(orgs, storage, collection)
    before = [(each.id, each.state) for each in await rows(orgs, Document)]
    jobs = len(await rows(orgs, Job))

    with pytest.raises(error):
        await retry(orgs, new_id() if why == "unknown" else added.id, owner)
    assert [(each.id, each.state) for each in await rows(orgs, Document)] == before
    assert len(await rows(orgs, Job)) == jobs
    assert await entries(orgs, "knowledge.document.retry") == []


async def test_of_two_retries_at_once_one_is_recorded(orgs: Orgs, storage: Storage) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    await work(orgs, storage)
    refused: list[DocumentNotFailed] = []

    async def one() -> None:
        try:
            await retry(orgs, added.id, owner)
        except DocumentNotFailed as error:
            refused.append(error)

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(one)
        tasks.start_soon(one)

    assert len(refused) == 1
    assert len(await entries(orgs, "knowledge.document.retry")) == 1
