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
    MAX_FAILED_SIGNINS,
    AccountLocked,
    EmailTaken,
    InvalidCredentials,
    InvalidDisplayName,
    NotAuthenticated,
    Role,
    SignedIn,
    User,
    WeakPassword,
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


async def test_a_takeover_ends_every_session_the_account_had(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    earlier = [await attempt(org), await attempt(org)]  # two devices
    await take_over(org)
    mine = await attempt(org, password=THEIRS)
    async with database.org_session(org_id) as session:
        for theirs in earlier:
            with pytest.raises(NotAuthenticated):
                await authenticate(session, theirs.token.payload)
        assert (await authenticate(session, mine.token.payload)).roles == ["Author"]


async def test_a_takeover_keeps_no_name_unless_one_is_given(
    org: tuple[Database, uuid.UUID],
) -> None:
    user, _ = await take_over(org)
    assert user.display_name == ""  # it was "Grace", the impostor's to choose


async def test_a_takeover_clears_the_lockout_and_lets_the_account_sign_in_again(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    for _ in range(MAX_FAILED_SIGNINS):  # the real person's guesses lock the account
        with pytest.raises(InvalidCredentials):
            await attempt(org, password=THEIRS)
    with pytest.raises(AccountLocked):
        await attempt(org)
    async with database.org_session(org_id) as session:
        await session.execute(update(User).where(User.roles == []).values(is_active=False))
    user, _ = await take_over(org)
    assert (user.is_active, user.locked_until, user.failed_signins) == (True, None, 0)
    assert (await attempt(org, password=THEIRS)).user.roles == ["Author"]


async def test_a_takeover_starts_the_count_of_wrong_passwords_again(
    org: tuple[Database, uuid.UUID],
) -> None:
    for _ in range(MAX_FAILED_SIGNINS - 1):  # one short of the lock, so the count still stands
        with pytest.raises(InvalidCredentials):
            await attempt(org, password=THEIRS)
    user, _ = await take_over(org)
    assert user.failed_signins == 0
    with pytest.raises(InvalidCredentials):
        await attempt(org)  # one more mistake doesn't lock the account
    assert (await attempt(org, password=THEIRS)).user.id == user.id


@pytest.mark.parametrize(
    ("email", "replace_waiting", "said"),
    [
        ("ada@example.com", True, "That account already has a role, so it is never replaced."),
        ("grace@example.com", False, "A user with that email already exists."),
    ],
    ids=["has-a-role", "without-the-flag"],
)
async def test_an_account_with_a_role_or_a_taken_email_without_the_flag_is_left_alone(
    org: tuple[Database, uuid.UUID], email: str, replace_waiting: bool, said: str
) -> None:
    before = len(await entries(org))
    with pytest.raises(EmailTaken) as refused:
        await take_over(org, email, replace_waiting=replace_waiting)
    assert refused.value.message == said
    assert len(await entries(org)) == before
    assert (await attempt(org, email)).user.email == email  # its password is as it was


@pytest.mark.parametrize(
    ("password", "display_name", "error"),
    [("short", "", WeakPassword), (THEIRS, "n" * 201, InvalidDisplayName)],
    ids=["weak-password", "long-name"],
)
async def test_a_takeover_that_is_refused_changes_nothing(
    org: tuple[Database, uuid.UUID], password: str, display_name: str, error: type[Exception]
) -> None:
    session_of_theirs = await attempt(org)
    with pytest.raises(error):
        await take_over(org, password=password, display_name=display_name)
    database, org_id = org
    async with database.org_session(org_id) as session:
        user = await authenticate(session, session_of_theirs.token.payload)
    assert (user.roles, user.display_name) == ([], "Grace")


@pytest.mark.parametrize("replace_waiting", [False, True])
async def test_an_email_nobody_has_is_created_with_or_without_the_flag(
    org: tuple[Database, uuid.UUID], replace_waiting: bool
) -> None:
    user, taken_over = await take_over(org, "Hedy@example.com", replace_waiting=replace_waiting)
    assert (user.email, user.roles, taken_over) == ("hedy@example.com", ["Author"], False)
    created = (await entries(org))[-1]
    assert (created.type, created.actor) == (EntryType.USER_CREATE, "system")
