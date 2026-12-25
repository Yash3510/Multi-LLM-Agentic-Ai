import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest

from fource.db import Base, Database, Org
from fource.identity import (
    NotAuthenticated,
    Role,
    SignedIn,
    User,
    authenticate,
    create_user,
    sign_in,
)

pytestmark = pytest.mark.anyio
SECRET = "s" * 40
PASSWORD = "correct horse battery"
TTL = timedelta(hours=8)


@pytest.fixture
async def org(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    """An organisation with one Admin, ada, and grace, a sign-up still waiting."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'takeover.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session() as session:
        row = Org(slug="default", name="Default")
        session.add(row)
        await session.commit()
    async with database.org_session(row.id) as session:
        await create_user(session, email="ada@example.com", password=PASSWORD, roles=[Role.ADMIN])
        await create_user(
            session, email="grace@example.com", password=PASSWORD, roles=[], display_name="Grace"
        )
    yield database, row.id
    await database.dispose()


async def attempt(
    org: tuple[Database, uuid.UUID], email: str = "grace@example.com", password: str = PASSWORD
) -> SignedIn:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await sign_in(session, email=email, password=password, secret=SECRET, ttl=TTL)


async def test_a_token_carries_its_users_version_and_a_later_one_ends_it(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    before = await attempt(org)
    async with database.org_session(org_id) as session:
        user = await session.get(User, before.user.id)
        assert user is not None
        user.token_version = 1
    after = await attempt(org)
    assert (before.token.payload.version, after.token.payload.version) == (0, 1)
    async with database.org_session(org_id) as session:
        with pytest.raises(NotAuthenticated) as refused:
            await authenticate(session, before.token.payload)
        assert (await authenticate(session, after.token.payload)).email == "grace@example.com"
    assert refused.value.message == "Sign in again."  # as a signed-out token answers
