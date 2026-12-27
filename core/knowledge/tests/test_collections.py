import uuid
from datetime import UTC, datetime

import pytest

from fource.common import new_id
from fource.db import Database
from fource.identity import User
from fource.knowledge import (
    Classification,
    Collection,
    CollectionNameTaken,
    CollectionNotFound,
    Document,
    DocumentState,
    collection_summary,
    create_collection,
    get_collection,
    list_collections,
    may_manage,
)
from fource.ledger import Entry, read_entries
from fource.storage import StoredFile

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]


async def a_user(database: Database, org_id: uuid.UUID) -> uuid.UUID:
    user_id = new_id()
    async with database.org_session(org_id) as session:
        session.add(User(id=user_id, email=f"{user_id.hex}@example.com", password_hash="x"))
    return user_id


async def create(
    database: Database, org_id: uuid.UUID, owner: uuid.UUID, name: str, description: str = ""
) -> uuid.UUID:
    async with database.org_session(org_id) as session:
        collection = await create_collection(
            session,
            name=name,
            description=description,
            classification=Classification.CONFIDENTIAL,
            owner=owner,
        )
    return collection.id


async def entries(database: Database, org_id: uuid.UUID) -> list[Entry]:
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_a_new_collection_belongs_to_its_creator_and_is_recorded(orgs: Orgs) -> None:
    database, org_id, _ = orgs
    owner = await a_user(database, org_id)
    created = await create(database, org_id, owner, "Handbooks", "How the team works.")
    [entry] = await entries(database, org_id)
    assert (entry.type, entry.actor) == ("knowledge.collection.create", f"user:{owner}")
    assert entry.refs == {"collection": str(created), "classification": "CONFIDENTIAL"}
    assert "Handbooks" not in str(entry.to_dict())


async def test_a_name_taken_in_the_organisation_is_refused(orgs: Orgs) -> None:
    database, first, second = orgs
    owner = await a_user(database, first)
    await create(database, first, owner, "Handbooks")
    with pytest.raises(CollectionNameTaken):
        await create(database, first, owner, "  Handbooks ")
    assert len(await entries(database, first)) == 1
    await create(database, second, await a_user(database, second), "Handbooks")


@pytest.mark.parametrize("name", ["", "   ", "x" * 101, "bell\x07", "two\nlines"])
async def test_a_name_is_1_to_100_printable_characters(orgs: Orgs, name: str) -> None:
    database, org_id, _ = orgs
    with pytest.raises(ValueError, match="a collection name"):
        await create(database, org_id, await a_user(database, org_id), name)
    assert await entries(database, org_id) == []


@pytest.mark.parametrize("description", ["x" * 1001, "nul\x00"])
async def test_a_description_is_at_most_1000_characters_of_text(
    orgs: Orgs, description: str
) -> None:
    database, org_id, _ = orgs
    with pytest.raises(ValueError, match="a description"):
        await create(database, org_id, await a_user(database, org_id), "Handbooks", description)


async def test_the_name_and_description_are_trimmed(orgs: Orgs) -> None:
    database, org_id, _ = orgs
    async with database.org_session(org_id) as session:
        collection = await create_collection(
            session,
            name="  " + "x" * 100 + " ",
            description=" one\ntwo \n",
            classification=Classification.INTERNAL,
            owner=await a_user(database, org_id),
        )
    assert (collection.name, collection.description) == ("x" * 100, "one\ntwo")


async def test_a_rollback_takes_the_collection_with_its_entry(orgs: Orgs) -> None:
    database, org_id, _ = orgs
    owner = await a_user(database, org_id)
    async with database.org_session(org_id) as session:
        await create_collection(
            session,
            name="Handbooks",
            description="",
            classification=Classification.INTERNAL,
            owner=owner,
        )
        await session.rollback()
    assert await entries(database, org_id) == []
    await create(database, org_id, owner, "Handbooks")  # the name is free again


async def a_document(
    database: Database,
    org_id: uuid.UUID,
    collection_id: uuid.UUID,
    state: DocumentState,
    *,
    parsed: int | None = None,
    removed: bool = False,
) -> None:
    """A document row as ingest would leave it, with a stored file of its own. `parsed` is the
    day of December 2026 it was read."""
    file_id, user = new_id(), await a_user(database, org_id)
    async with database.org_session(org_id) as session:
        session.add(
            StoredFile(
                id=file_id,
                name="notes.txt",
                content_type="text/plain",
                size=1,
                sha256=file_id.hex * 2,
                created_by="system",
            )
        )
        await session.flush()
        session.add(
            Document(
                collection_id=collection_id,
                file_id=file_id,
                kind="txt",
                sha256=file_id.hex * 2,
                state=state,
                added_by=user,
                parsed_at=None if parsed is None else datetime(2026, 12, parsed, tzinfo=UTC),
                removed_at=datetime(2026, 12, 26, tzinfo=UTC) if removed else None,
            )
        )


async def test_the_list_counts_each_collections_live_documents(orgs: Orgs) -> None:
    database, org_id, _ = orgs
    owner = await a_user(database, org_id)
    full = await create(database, org_id, owner, "Beta")
    await create(database, org_id, owner, "alpha")
    for state in (DocumentState.SCANNING, DocumentState.PARSING, DocumentState.FAILED):
        await a_document(database, org_id, full, state)
    await a_document(database, org_id, full, DocumentState.PARSED, parsed=3)
    await a_document(database, org_id, full, DocumentState.PARSED, parsed=2)
    await a_document(database, org_id, full, DocumentState.PARSED, parsed=9, removed=True)
    async with database.org_session(org_id) as session:
        empty, counted = await list_collections(session)
        alone = await collection_summary(session, full)
    assert (empty.collection.name, empty.documents, empty.ingesting) == ("alpha", 0, 0)
    assert empty.last_parsed_at is None
    assert (counted.collection.name, counted.documents, counted.ingesting) == ("Beta", 2, 2)
    assert counted.last_parsed_at == datetime(2026, 12, 3, tzinfo=UTC)
    assert alone == counted


async def test_a_collection_is_summarised_with_its_owners_name(orgs: Orgs) -> None:
    database, org_id, _ = orgs
    owner = new_id()
    async with database.org_session(org_id) as session:
        session.add(User(id=owner, email="ada@example.com", password_hash="x", display_name="Ada"))
    created = await create(database, org_id, owner, "Handbooks")
    async with database.org_session(org_id) as session:
        summary = await collection_summary(session, created)
        assert summary.collection is await get_collection(session, created)
    assert summary.owner_name == "Ada"


async def test_another_organisations_collection_is_not_found(orgs: Orgs) -> None:
    database, first, second = orgs
    created = await create(database, first, await a_user(database, first), "Handbooks")
    async with database.org_session(second) as session:
        with pytest.raises(CollectionNotFound):
            await get_collection(session, created)
        with pytest.raises(CollectionNotFound):
            await collection_summary(session, created)
        assert await list_collections(session) == []


@pytest.mark.parametrize(
    ("owns", "roles", "allowed"),
    [
        (True, ["Viewer"], True),
        (False, ["Admin"], True),
        (False, ["Viewer", "Author"], False),
        (False, [], False),
    ],
)
def test_the_owner_or_an_admin_may_manage(owns: bool, roles: list[str], allowed: bool) -> None:
    owner = new_id()
    collection = Collection(name="Handbooks", owner_id=owner)
    assert may_manage(collection, owner if owns else new_id(), roles) is allowed
