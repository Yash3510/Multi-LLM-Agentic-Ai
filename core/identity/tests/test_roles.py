import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.db import Base, Database, Org
from fource.identity import (
    Forbidden,
    LastAdmin,
    Role,
    User,
    UserNotFound,
    create_user,
    set_roles,
)
from fource.ledger import Entry, EntryType, read_entries

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"


@pytest.fixture
async def org(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    """An organisation set up with one Admin, ada@example.com."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'roles.db').as_posix()}")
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


async def add(
    org: tuple[Database, uuid.UUID], email: str, roles: list[Role], *, active: bool = True
) -> uuid.UUID:
    database, org_id = org
    async with database.org_session(org_id) as session:
        user = await create_user(session, email=email, password=PASSWORD, roles=roles)
        user.is_active = active
        return user.id


async def id_of(org: tuple[Database, uuid.UUID], email: str) -> uuid.UUID:
    database, org_id = org
    async with database.org_session(org_id) as session:
        found = await session.scalar(select(User.id).where(User.email == email))
    assert found is not None
    return found


async def roles_set(
    org: tuple[Database, uuid.UUID],
    user: uuid.UUID,
    roles: list[Role | str],
    by: uuid.UUID | None,
) -> User:
    return (await change(org, user, roles, by))[0]


async def change(
    org: tuple[Database, uuid.UUID],
    user: uuid.UUID,
    roles: list[Role | str],
    by: uuid.UUID | None,
) -> tuple[User, int | None]:
    """The role change as set_roles answers it: the person and the entry's number."""
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await set_roles(session, user, roles, by=by)


async def entries(org: tuple[Database, uuid.UUID]) -> list[Entry]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_new_roles_are_kept_once_each_in_the_eights_order_and_recorded(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada, grace = await id_of(org, "ada@example.com"), await add(org, "grace@example.com", [])
    wanted: list[Role | str] = ["Skill Approver", Role.REVIEWER, "Author", "Reviewer"]
    changed, number = await change(org, grace, wanted, ada)
    assert changed.roles == ["Author", "Reviewer", "Skill Approver"]
    last = (await entries(org))[-1]
    assert number == last.seq
    assert (last.type, last.actor) == (EntryType.CONFIG_CHANGE, f"user:{ada}")
    value = "Author,Reviewer,Skill Approver"
    assert last.refs == {"user": str(grace), "field": "roles", "value": value}


async def test_taking_every_role_away_is_recorded_as_any_change(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada = await id_of(org, "ada@example.com")
    grace = await add(org, "grace@example.com", [Role.VIEWER])
    assert (await roles_set(org, grace, [], ada)).roles == []
    last = (await entries(org))[-1]
    assert (last.type, last.refs) == (
        EntryType.CONFIG_CHANGE,
        {"user": str(grace), "field": "roles", "value": ""},
    )


async def test_the_roles_a_person_already_holds_write_no_entry(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada = await id_of(org, "ada@example.com")
    before = len(await entries(org))
    unchanged, number = await change(org, ada, [Role.ADMIN, Role.ADMIN], ada)
    assert (unchanged.roles, number) == (["Admin"], None)
    assert len(await entries(org)) == before


async def test_roles_stored_out_of_order_or_twice_are_held_all_the_same(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada = await id_of(org, "ada@example.com")
    bo = await add(org, "bo@example.com", [Role.VIEWER, Role.ADMIN, Role.VIEWER])  # as typed
    before = len(await entries(org))
    held = await roles_set(org, bo, [Role.ADMIN, Role.VIEWER], ada)
    assert held.roles == ["Viewer", "Admin", "Viewer"]  # nothing changed
    assert len(await entries(org)) == before


async def test_the_last_active_admin_keeps_the_admin_role(org: tuple[Database, uuid.UUID]) -> None:
    ada = await id_of(org, "ada@example.com")
    await add(org, "old@example.com", [Role.ADMIN], active=False)  # an inactive one is not counted
    before = len(await entries(org))
    with pytest.raises(LastAdmin) as refused:
        await roles_set(org, ada, [Role.AUTHOR], ada)
    assert (refused.value.code, refused.value.status) == ("last_admin", 409)
    await add(org, "grace@example.com", [Role.ADMIN])
    assert (await roles_set(org, ada, [Role.AUTHOR], ada)).roles == ["Author"]  # handed over
    assert len(await entries(org)) == before + 2  # Grace and Ada's change; the refusal wrote none


async def test_only_an_active_admin_may_change_roles(org: tuple[Database, uuid.UUID]) -> None:
    alan = await add(org, "alan@example.com", [Role.AUTHOR])
    gone = await add(org, "gone@example.com", [Role.ADMIN], active=False)
    for acting in (alan, gone, uuid.uuid4()):
        with pytest.raises(Forbidden) as refused:
            await roles_set(org, alan, [Role.ADMIN], acting)
        assert (refused.value.code, refused.value.role) == ("forbidden", "Admin")


async def test_the_acting_admin_is_read_afresh_once_the_lock_is_held(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada, bob = await id_of(org, "ada@example.com"), await add(org, "bob@example.com", [Role.ADMIN])
    grace = await add(org, "grace@example.com", [])
    database, org_id = org
    async with database.org_session(org_id) as session:
        acting = await session.get(User, ada)  # this session now holds Ada as an Admin
        assert acting is not None and Role.ADMIN in acting.roles
        await roles_set(org, ada, [Role.VIEWER], bob)  # meanwhile Bob takes her Admin role
        with pytest.raises(Forbidden):
            await set_roles(session, grace, [Role.VIEWER], by=ada)


async def test_the_person_is_read_afresh_once_the_lock_is_held(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada, grace = await id_of(org, "ada@example.com"), await add(org, "grace@example.com", [])
    database, org_id = org
    async with database.org_session(org_id) as session:
        loaded = await session.get(User, grace)  # this session now holds Grace with no role
        assert loaded is not None and loaded.roles == []
        await roles_set(org, grace, [Role.VIEWER], ada)  # meanwhile she becomes a Viewer
        before = len(await entries(org))
        await set_roles(session, grace, [Role.VIEWER], by=ada)  # so this changes nothing
    assert len(await entries(org)) == before


async def test_an_unknown_person_or_one_in_another_organisation_is_not_found(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada = await id_of(org, "ada@example.com")
    database, _ = org
    async with database.session() as session:
        other = Org(slug="other", name="Other")
        session.add(other)
        await session.commit()
    async with database.org_session(other.id) as session:
        eve = await create_user(session, email="eve@example.com", password=PASSWORD, roles=[])
        eve_id = eve.id
    for user in (uuid.uuid4(), eve_id):
        with pytest.raises(UserNotFound) as missing:
            await roles_set(org, user, [Role.VIEWER], ada)
        assert (missing.value.code, missing.value.status) == ("not_found", 404)


async def test_an_unknown_role_is_refused(org: tuple[Database, uuid.UUID]) -> None:
    ada = await id_of(org, "ada@example.com")
    with pytest.raises(ValueError):
        await roles_set(org, ada, ["Boss"], ada)


async def test_the_command_line_changes_roles_as_the_system(
    org: tuple[Database, uuid.UUID],
) -> None:
    grace = await add(org, "grace@example.com", [])
    assert (await roles_set(org, grace, ["Viewer"], None)).roles == ["Viewer"]
    last = (await entries(org))[-1]
    assert (last.type, last.actor) == (EntryType.CONFIG_CHANGE, "system")
    assert last.refs == {"user": str(grace), "field": "roles", "value": "Viewer"}


async def test_the_command_line_still_keeps_an_active_admin(
    org: tuple[Database, uuid.UUID],
) -> None:
    ada = await id_of(org, "ada@example.com")
    before = len(await entries(org))
    with pytest.raises(LastAdmin):
        await roles_set(org, ada, [Role.VIEWER], None)
    assert len(await entries(org)) == before


async def test_a_deactivated_admin_may_lose_the_role_when_no_admin_is_active(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    old = await add(org, "old@example.com", [Role.ADMIN], active=False)
    async with database.org_session(org_id) as session:
        ada = await session.scalar(select(User).where(User.email == "ada@example.com"))
        assert ada is not None
        ada.is_active = False  # no active Admin is left to keep
    assert (await roles_set(org, old, [], None)).roles == []
