import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.db import Base, Database, Org
from fource.identity import (
    EmailTaken,
    Role,
    SignedIn,
    User,
    client_address_digest,
    create_user,
    sign_up,
)
from fource.ledger import Entry, EntryType, read_entries

pytestmark = pytest.mark.anyio
SECRET = "s" * 40
PASSWORD = "correct horse battery"
TTL = timedelta(hours=8)
ADDRESS = "10.0.0.7"


@pytest.fixture
async def org(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    """An organisation set up with one Admin, ada@example.com."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'accounts.db').as_posix()}")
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


async def sign_up_with(
    org: tuple[Database, uuid.UUID], email: str = "grace@example.com", *, allowed: bool = True
) -> SignedIn:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await sign_up(
            session,
            email=email,
            password=PASSWORD,
            display_name="Grace",
            secret=SECRET,
            ttl=TTL,
            address=ADDRESS,
            allowed=allowed,
        )


async def entries(org: tuple[Database, uuid.UUID]) -> list[Entry]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def emails(org: tuple[Database, uuid.UUID]) -> list[str]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return list((await session.scalars(select(User.email).order_by(User.email))).all())


async def test_sign_up_makes_a_waiting_account_and_signs_it_in(
    org: tuple[Database, uuid.UUID],
) -> None:
    result = await sign_up_with(org)
    grace = result.user
    assert (grace.email, grace.display_name, grace.roles) == ("grace@example.com", "Grace", [])
    assert grace.last_signin_at is not None and result.token.payload.user_id == grace.id
    _, created, signed_in = await entries(org)
    assert (created.type, created.actor) == (EntryType.USER_CREATE, f"user:{grace.id}")
    assert created.refs == {"user": str(grace.id), "roles": "", "via": "signup"}
    assert (signed_in.type, signed_in.actor) == (EntryType.SIGNIN_SUCCESS, f"user:{grace.id}")


async def test_a_taken_email_is_refused_and_recorded_with_the_account(
    org: tuple[Database, uuid.UUID],
) -> None:
    with pytest.raises(EmailTaken):
        await sign_up_with(org, " ADA@example.com")
    ada, refused = await entries(org)  # committed before the error, so it survived
    assert (refused.type, refused.actor) == (EntryType.SIGNUP_REFUSED, "anonymous")
    assert refused.refs == {"reason": "email_taken", "user": ada.refs["user"]}
    assert refused.inputs_sha256 == client_address_digest(ADDRESS, SECRET)
    assert await emails(org) == ["ada@example.com"]
