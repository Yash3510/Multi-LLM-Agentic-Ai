import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.db import Base, Database, Org
from fource.identity import (
    Forbidden,
    OrgSettings,
    Role,
    Signup,
    SignupClosed,
    User,
    create_user,
    org_signup,
    set_signup,
    sign_up,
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


async def add(
    org: tuple[Database, uuid.UUID], email: str, roles: list[Role], *, active: bool = True
) -> uuid.UUID:
    database, org_id = org
    async with database.org_session(org_id) as session:
        user = await create_user(session, email=email, password=PASSWORD, roles=roles)
        user.is_active = active
        return user.id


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


async def test_setting_the_default_on_a_fresh_organisation_writes_nothing(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    before = len(await entries(org))
    assert await switched(org, "approval", await id_of(org, "ada@example.com")) == "approval"
    assert len(await entries(org)) == before
    async with database.org_session(org_id) as session:
        assert await session.scalar(select(OrgSettings)) is None  # no row for no change


async def test_only_an_active_admin_changes_the_switch(org: tuple[Database, uuid.UUID]) -> None:
    viewer = await add(org, "vic@example.com", [Role.VIEWER])
    stopped = await add(org, "old@example.com", [Role.ADMIN], active=False)
    before = len(await entries(org))
    for by in (viewer, stopped):
        with pytest.raises(Forbidden) as refused:
            await switched(org, "off", by)
        assert refused.value.role == "Admin"
    assert await switch_of(org) == "approval"
    assert len(await entries(org)) == before


async def test_sign_up_is_refused_while_the_organisation_has_it_off(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    await switched(org, "off", await id_of(org, "ada@example.com"))
    with pytest.raises(SignupClosed):
        async with database.org_session(org_id) as session:
            await sign_up(
                session,
                email="grace@example.com",
                password=PASSWORD,
                display_name="Grace",
                secret="s" * 40,
                ttl=timedelta(hours=8),
                address="10.0.0.7",
                allowed=True,  # the server takes sign-ups; the organisation doesn't
            )
    last = (await entries(org))[-1]
    assert (last.type, last.refs) == (EntryType.SIGNUP_REFUSED, {"reason": "signup_closed"})
    async with database.org_session(org_id) as session:
        assert await session.scalar(select(User).where(User.email == "grace@example.com")) is None


async def test_each_organisation_has_its_own_switch(org: tuple[Database, uuid.UUID]) -> None:
    database, _ = org
    async with database.session() as session:
        other = Org(slug="other", name="Other")
        session.add(other)
        await session.commit()
    await switched(org, "off", await id_of(org, "ada@example.com"))
    assert await switch_of((database, other.id)) == "approval"
