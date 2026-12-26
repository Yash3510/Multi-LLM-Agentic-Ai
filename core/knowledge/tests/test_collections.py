import uuid

import pytest

from fource.common import new_id
from fource.db import Database
from fource.identity import User
from fource.knowledge import (
    Classification,
    CollectionNameTaken,
    create_collection,
)
from fource.ledger import Entry, read_entries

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
