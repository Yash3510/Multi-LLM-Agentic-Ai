import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.db import Base, Database, Org
from fource.identity import (
    Role,
    Signup,
    User,
    create_user,
    org_signup,
    set_signup,
)
from fource.ledger import Entry, EntryType, read_entries

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"


@pytest.fixture
async def org(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    """An organisation set up with one Admin, ada@example.com."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'switch.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session() as session:
        row = Org(slug="default", name="Default")
        session.add(row)
        await session.commit()
    async with database.org_session(row.id) as session:
        await create_user(session, email="ada@example.com", password=PASSWORD, roles=[Role.ADMIN])
    yield database, row.id
    await database.dispose()


async def id_of(org: tuple[Database, uuid.UUID], email: str) -> uuid.UUID:
    database, org_id = org
    async with database.org_session(org_id) as session:
        found = await session.scalar(select(User.id).where(User.email == email))
    assert found is not None
    return found


async def switch_of(org: tuple[Database, uuid.UUID]) -> str:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await org_signup(session)


async def switched(org: tuple[Database, uuid.UUID], value: Signup, by: uuid.UUID) -> str:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await set_signup(session, value, by=by)


async def entries(org: tuple[Database, uuid.UUID]) -> list[Entry]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_an_organisation_takes_sign_ups_until_an_admin_turns_them_off(
    org: tuple[Database, uuid.UUID],
) -> None:
    assert await switch_of(org) == "approval"  # no settings row yet: the default
    ada = await id_of(org, "ada@example.com")
    assert await switched(org, "off", ada) == "off"
    assert await switch_of(org) == "off"
    last = (await entries(org))[-1]
    assert (last.type, last.actor) == (EntryType.CONFIG_CHANGE, f"user:{ada}")
    assert last.refs == {"field": "signup", "value": "off"}


async def test_turning_it_back_on_is_recorded_and_leaving_it_as_it_is_is_not(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada = await id_of(org, "ada@example.com")
    await switched(org, "off", ada)
    before = len(await entries(org))
    assert await switched(org, "off", ada) == "off"
    assert len(await entries(org)) == before
    assert await switched(org, "approval", ada) == "approval"
    assert await switch_of(org) == "approval"
    assert (await entries(org))[-1].refs == {"field": "signup", "value": "approval"}
