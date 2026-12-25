import sqlite3
import uuid
from collections.abc import AsyncIterator
from contextlib import closing
from datetime import timedelta
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from sqlalchemy import update

from fource.db import Base, Database, Org
from fource.identity import (
    InvalidCredentials,
    NotAuthenticated,
    Role,
    SignedIn,
    User,
    add_user,
    authenticate,
    create_user,
    hash_password,
    sign_in,
)
from fource.ledger import Entry, EntryType, read_entries

pytestmark = pytest.mark.anyio
SECRET = "s" * 40
PASSWORD = "correct horse battery"
TTL = timedelta(hours=8)
THEIRS = "the real person's own password"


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


async def test_a_sign_ins_rehash_never_puts_a_changed_password_back(
    org: tuple[Database, uuid.UUID], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The password changes after sign-in has checked the old one and before it writes the newer
    hash of it, as a takeover's can."""
    database, org_id = org
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
    async with database.org_session(org_id) as session:
        await session.execute(update(User).values(password_hash=weak))
    changed = hash_password("the real person's own password")

    def changed_meanwhile(stored: str) -> bool:
        with closing(sqlite3.connect(tmp_path / "takeover.db")) as other, other:
            other.execute("UPDATE users SET password_hash = ?", (changed,))
        return True

    monkeypatch.setattr("fource.identity.service.needs_rehash", changed_meanwhile)
    await attempt(org)
    with closing(sqlite3.connect(tmp_path / "takeover.db")) as other:
        stored = {row[0] for row in other.execute("SELECT password_hash FROM users")}
    assert stored == {changed}


async def take_over(
    org: tuple[Database, uuid.UUID],
    email: str = "grace@example.com",
    *,
    password: str = THEIRS,
    roles: list[str] | None = None,
    display_name: str = "",
    replace_waiting: bool = True,
) -> tuple[User, bool]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await add_user(
            session,
            email=email,
            password=password,
            roles=[Role.AUTHOR] if roles is None else roles,
            display_name=display_name,
            replace_waiting=replace_waiting,
        )


async def entries(org: tuple[Database, uuid.UUID]) -> list[Entry]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_a_waiting_account_is_taken_over_for_the_person_its_email_belongs_to(
    org: tuple[Database, uuid.UUID],
) -> None:
    impostor = (await attempt(org)).user
    user, taken_over = await take_over(
        org, " Grace@Example.com", roles=["Reviewer", "Author", "Reviewer"], display_name="G. H."
    )
    assert taken_over and user.id == impostor.id
    assert (user.roles, user.display_name) == (["Author", "Reviewer"], "G. H.")
    with pytest.raises(InvalidCredentials):
        await attempt(org)  # the password it was signed up with
    assert (await attempt(org, password=THEIRS)).user.id == user.id
    (replaced,) = [entry for entry in await entries(org) if entry.type == EntryType.USER_REPLACE]
    refs = {"user": str(user.id), "roles": "Author,Reviewer", "via": "command"}
    assert (replaced.actor, replaced.refs) == ("system", refs)
