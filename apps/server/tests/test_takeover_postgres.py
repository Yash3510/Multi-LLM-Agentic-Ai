"""Taking over a waiting account as the app role, under row-level security, with transactions
that really run side by side."""

import asyncio
import uuid

import pytest
from sqlalchemy import text

from fource.db import Database, lock_org
from fource.identity import Role, User, add_user, create_user
from fource.server.migrate import upgrade

pytestmark = [pytest.mark.postgres, pytest.mark.anyio]
PASSWORD = "correct horse battery"
THEIRS = "the real person's own password"


@pytest.fixture
def app_url(postgres: tuple[str, str]) -> str:
    """The migrated database, as the app role. Sync: migrations run their own event loop."""
    owner, app = postgres
    upgrade(owner)
    return app


async def default_org(database: Database) -> uuid.UUID:
    org_id = await database.org_id("default")
    assert org_id is not None
    return org_id


async def add(database: Database, org_id: uuid.UUID, email: str, *, replace: bool) -> User:
    async with database.org_session(org_id) as session:
        user, _ = await add_user(
            session,
            email=email,
            password=THEIRS,
            roles=[Role.AUTHOR],
            replace_waiting=replace,
        )
        return user


async def until_one_waits(database: Database, racing: asyncio.Task[object]) -> None:
    """Returns once a backend of this test's database waits for a lock, or `racing` has ended
    without ever waiting."""
    waiting = text(  # in this test's database only: others share the server
        "SELECT count(*) FROM pg_locks WHERE NOT granted AND pid IN"
        " (SELECT pid FROM pg_stat_activity WHERE datname = current_database())"
    )
    async with asyncio.timeout(10):
        while not racing.done():
            async with database.session() as session:
                if (await session.execute(waiting)).scalar_one() > 0:
                    return
            await asyncio.sleep(0.05)


async def test_create_user_waits_for_the_organisation_lock_on_postgres(app_url: str) -> None:
    database = Database(app_url)
    try:
        org_id = await default_org(database)
        async with database.org_session(org_id) as holder:
            await lock_org(holder)
            racing = asyncio.create_task(add(database, org_id, "hedy@example.com", replace=False))
            await until_one_waits(database, racing)
            waited = not racing.done()
        await asyncio.wait_for(racing, 10)
    finally:
        await database.dispose()
    assert waited


async def test_a_takeover_leaves_an_account_approved_meanwhile_alone_on_postgres(
    app_url: str,
) -> None:
    database = Database(app_url)
    try:
        org_id = await default_org(database)
        async with database.org_session(org_id) as session:
            await create_user(session, email="grace@example.com", password=PASSWORD, roles=[])
        async with database.org_session(org_id) as holder:
            await lock_org(holder)
            await holder.execute(text("UPDATE users SET roles = '[\"Viewer\"]'"))
            racing = asyncio.create_task(add(database, org_id, "grace@example.com", replace=True))
            await until_one_waits(database, racing)
        (outcome,) = await asyncio.gather(racing, return_exceptions=True)
        async with database.org_session(org_id) as session:
            stored = (await session.execute(text("SELECT roles, token_version FROM users"))).one()
    finally:
        await database.dispose()
    assert type(outcome).__name__ == "EmailTaken"
    assert tuple(stored) == (["Viewer"], 0)
