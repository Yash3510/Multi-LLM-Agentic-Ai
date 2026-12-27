import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.db import Base, Database, Org
from fource.identity import (
    EmailTaken,
    InvalidDisplayName,
    InvalidEmail,
    Role,
    SetupNeeded,
    SignedIn,
    SignupClosed,
    User,
    WeakPassword,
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


@pytest.fixture
async def fresh(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    """An organisation with no user yet, so setup is open."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'fresh.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session() as session:
        row = Org(slug="default", name="Default")
        session.add(row)
        await session.commit()
    yield database, row.id
    await database.dispose()


async def sign_up_with(
    org: tuple[Database, uuid.UUID],
    email: str = "grace@example.com",
    *,
    allowed: bool = True,
    password: str = PASSWORD,
    display_name: str = "Grace",
) -> SignedIn:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await sign_up(
            session,
            email=email,
            password=password,
            display_name=display_name,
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


@pytest.mark.parametrize(
    ("email", "known"), [("grace@example.com", False), ("Ada@example.com", True)]
)
async def test_sign_up_switched_off_is_refused_and_recorded(
    org: tuple[Database, uuid.UUID], email: str, known: bool
) -> None:
    with pytest.raises(SignupClosed) as refused:
        await sign_up_with(org, email, allowed=False)
    assert (refused.value.code, refused.value.status) == ("signup_closed", 403)
    ada, entry = await entries(org)
    expected = {"reason": "signup_closed"} | ({"user": ada.refs["user"]} if known else {})
    assert (entry.type, entry.refs) == (EntryType.SIGNUP_REFUSED, expected)
    assert await emails(org) == ["ada@example.com"]


async def test_sign_up_before_setup_is_refused_and_recorded(
    fresh: tuple[Database, uuid.UUID],
) -> None:
    with pytest.raises(SetupNeeded) as refused:
        await sign_up_with(fresh)
    assert (refused.value.code, refused.value.status) == ("setup_needed", 409)
    (entry,) = await entries(fresh)
    assert (entry.type, entry.refs) == (EntryType.SIGNUP_REFUSED, {"reason": "setup_needed"})
    assert await emails(fresh) == []


@pytest.mark.parametrize(
    "email", ["\ud800@example.com", "a\x00@example.com"], ids=["surrogate", "nul"]
)
async def test_an_email_no_database_can_store_is_still_refused_and_recorded(
    org: tuple[Database, uuid.UUID], fresh: tuple[Database, uuid.UUID], email: str
) -> None:
    with pytest.raises(SignupClosed):
        await sign_up_with(org, email, allowed=False)
    _, entry = await entries(org)
    assert (entry.type, entry.refs) == (EntryType.SIGNUP_REFUSED, {"reason": "signup_closed"})
    with pytest.raises(SetupNeeded):
        await sign_up_with(fresh, email)
    (entry,) = await entries(fresh)
    assert (entry.type, entry.refs) == (EntryType.SIGNUP_REFUSED, {"reason": "setup_needed"})


async def test_sign_up_switched_off_before_setup_says_it_is_closed(
    fresh: tuple[Database, uuid.UUID],
) -> None:
    with pytest.raises(SignupClosed):
        await sign_up_with(fresh, allowed=False)
    (entry,) = await entries(fresh)
    assert (entry.type, entry.refs) == (EntryType.SIGNUP_REFUSED, {"reason": "signup_closed"})


@pytest.mark.parametrize(
    ("email", "password", "display_name", "error"),
    [
        ("grace@example.com", "short", "Grace", WeakPassword),
        ("not-an-email", PASSWORD, "Grace", InvalidEmail),
        ("grace@example.com", PASSWORD, "n" * 201, InvalidDisplayName),
    ],
    ids=["weak-password", "invalid-email", "long-name"],
)
async def test_an_invalid_sign_up_makes_nothing_and_records_nothing(
    org: tuple[Database, uuid.UUID],
    email: str,
    password: str,
    display_name: str,
    error: type[Exception],
) -> None:
    with pytest.raises(error):
        await sign_up_with(org, email, password=password, display_name=display_name)
    assert [entry.type for entry in await entries(org)] == [EntryType.USER_CREATE]
    assert await emails(org) == ["ada@example.com"]


async def test_two_sign_ups_with_one_email_at_once_make_one_account(
    org: tuple[Database, uuid.UUID],
) -> None:
    outcomes = await asyncio.gather(sign_up_with(org), sign_up_with(org), return_exceptions=True)
    assert sorted(type(outcome).__name__ for outcome in outcomes) == ["EmailTaken", "SignedIn"]
    assert await emails(org) == ["ada@example.com", "grace@example.com"]
    refused = [e.refs["reason"] for e in await entries(org) if e.type == EntryType.SIGNUP_REFUSED]
    assert refused == ["email_taken"]
