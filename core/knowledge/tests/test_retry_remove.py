"""Retrying a failed document and removing one, around a real worker."""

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
    Failed,
    Kind,
    Limits,
    NoScanner,
    Read,
    Reader,
    Scan,
    Scanner,
    ScanResult,
    add_document,
    create_collection,
    get_document,
    knowledge_jobs,
    remove_document,
    retry_document,
)
from fource.ledger import Entry, read_entries
from fource.storage import ERASE, Storage, StoredFile, erase_handler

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


async def work(
    orgs: Orgs, storage: Storage, scanner: Scanner | None = None, reader: Reader | None = None
) -> None:
    given = reader or Reader(LIMITS)
    jobs = knowledge_jobs(orgs[0], storage, scanner or NoScanner(), given, LIMITS)
    await Worker(orgs[0], jobs).run_once()


async def retry(orgs: Orgs, document_id: uuid.UUID, actor: uuid.UUID) -> None:
    async with orgs[0].org_session(orgs[1]) as session:
        await retry_document(session, document_id, actor=actor)


async def remove(
    orgs: Orgs,
    storage: Storage,
    document_id: uuid.UUID,
    actor: uuid.UUID,
    org_id: uuid.UUID | None = None,
) -> None:
    """Asked by the document's organisation, unless `org_id` names another."""
    async with orgs[0].org_session(org_id or orgs[1]) as session:
        await remove_document(session, storage, document_id, actor=actor)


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


async def test_a_retry_reads_again_a_document_the_session_already_holds(
    orgs: Orgs, storage: Storage
) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    await work(orgs, storage)
    async with orgs[0].org_session(orgs[1]) as session:
        held = await get_document(session, collection.id, added.id)
        await retry(orgs, added.id, owner)  # another request's, committed since the look-up
        with pytest.raises(DocumentNotFailed):
            await retry_document(session, added.id, actor=owner)
        assert held.state == "scanning"
    assert len(await entries(orgs, "knowledge.document.retry")) == 1


async def test_removing_a_document_deletes_its_pages_and_erases_its_file(
    orgs: Orgs, storage: Storage
) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection, b"Line 3 stopped.\n")
    await work(orgs, storage)
    await remove(orgs, storage, added.id, owner)

    [document] = await rows(orgs, Document)  # the row stays, for the ledger
    assert document.removed_at and document.removed_by == owner
    assert await rows(orgs, DocumentPage) == []
    await Worker(orgs[0], {ERASE: erase_handler(storage)}).run_once()
    [file] = await rows(orgs, StoredFile)
    assert file.deleted_at and file.erased_at
    [entry] = await entries(orgs, "knowledge.document.remove")
    assert (entry.actor, entry.inputs_sha256) == (f"user:{owner}", None)
    assert entry.refs == {
        "collection": str(collection.id),
        "document": str(added.id),
        "file": str(file.id),
    }
    again = await add(orgs, storage, collection, b"Line 3 stopped.\n")
    assert again.id != added.id


async def test_a_refused_document_can_be_removed_though_its_file_is_gone(
    orgs: Orgs, storage: Storage
) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    await work(orgs, storage, Flags())
    await remove(orgs, storage, added.id, owner)

    [document] = await rows(orgs, Document)
    assert document.removed_at
    assert len(await entries(orgs, "file.delete")) == 1


async def test_a_removal_reads_again_a_document_the_session_already_holds(
    orgs: Orgs, storage: Storage
) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    async with orgs[0].org_session(orgs[1]) as session:
        held = await get_document(session, collection.id, added.id)
        await work(orgs, storage, Flags())  # refuses it and deletes its file, since the look-up
        await remove_document(session, storage, added.id, actor=owner)
        assert held.reason_code == "refused"
    assert len(await entries(orgs, "file.delete")) == 1
    assert len(await entries(orgs, "knowledge.document.remove")) == 1


async def test_a_removal_while_the_file_is_read_wins(orgs: Orgs, storage: Storage) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)

    class RemovedMidRead(Reader):
        async def read(self, path: Path, kind: Kind, out: Path) -> Read | Failed:
            await remove(orgs, storage, added.id, owner)
            return await super().read(path, kind, out)

    await work(orgs, storage, reader=RemovedMidRead(LIMITS))

    [job] = [job for job in await rows(orgs, Job) if job.kind == "knowledge.ingest"]
    assert job.state == JobState.DONE
    assert await rows(orgs, DocumentPage) == []
    assert await entries(orgs, "knowledge.document.parse") == []


@pytest.mark.parametrize("why", ["removed", "another organisation's"])
async def test_there_is_no_such_document_to_remove(orgs: Orgs, storage: Storage, why: str) -> None:
    collection, owner = await a_collection(orgs)
    added = await add(orgs, storage, collection)
    if why == "removed":
        await remove(orgs, storage, added.id, owner)
    recorded = len(await entries(orgs, "knowledge.document.remove"))

    with pytest.raises(DocumentNotFound):
        await remove(orgs, storage, added.id, owner, None if why == "removed" else orgs[2])
    assert len(await entries(orgs, "knowledge.document.remove")) == recorded
