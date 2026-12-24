import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import FourceError, new_id, set_clock
from fource.db import Base, Database, Org
from fource.identity import (
    LOCK_DURATION,
    MAX_FAILED_SIGNINS,
    AccountLocked,
    EmailTaken,
    InvalidCredentials,
    InvalidEmail,
    NotAuthenticated,
    RevokedToken,
    Role,
    SignedIn,
    TokenPayload,
    User,
    authenticate,
    client_address_digest,
    create_user,
    list_users,
    needs_rehash,
    read_token,
    record_throttled,
    sign_in,
    sign_out,
    start_session,
    unknown_email_digest,
    verify_password,
)
from fource.ledger import Entry, EntryType, read_entries, sha256_hex, verify_ledger

pytestmark = pytest.mark.anyio
SECRET = "s" * 40
PASSWORD = "correct horse battery"
TTL = timedelta(hours=8)
# HMAC-SHA256 of b"nobody@example.com" under a key that is itself the HMAC-SHA256 of SECRET
# over b"4ce-ledger-unknown-email-v1", computed once with the standard library.
NOBODY_DIGEST = "a0a4affe9b729aad0b343c25e8303196946c2dc7ae88e6ff633b3e065b6b5c09"
# The same construction for b"10.0.0.7" with the context b"4ce-ledger-client-address-v1".
ADDRESS_DIGEST = "4ba225567f01d80c2c4a9b4f446294caeb8f1c45fe7eb8898965141428bd346e"


@pytest.fixture
async def org(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'identity.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session() as session:
        row = Org(slug="default", name="Default")
        session.add(row)
        await session.commit()
    async with database.org_session(row.id) as session:
        await create_user(session, email="Ada@Example.com", password=PASSWORD, roles=[Role.ADMIN])
    yield database, row.id
    await database.dispose()


@pytest.fixture
def clock() -> Iterator[list[datetime]]:
    moment = [datetime(2026, 10, 12, 9, 0, tzinfo=UTC)]
    set_clock(lambda: moment[0])
    yield moment
    set_clock(None)


def first_look_misses() -> Callable[[AsyncSession, uuid.UUID], Awaitable[bool]]:
    """A stand-in for the revocation check of a sign-out that lost a race: its first look came
    before the winner committed, and the next ones see the revocation."""
    looks = 0

    async def check(session: AsyncSession, token_id: uuid.UUID) -> bool:
        nonlocal looks
        looks += 1
        if looks == 1:
            return False
        found = await session.scalar(
            select(RevokedToken.id).where(RevokedToken.token_id == token_id)
        )
        return found is not None

    return check


async def attempt(org: tuple[Database, uuid.UUID], email: str, password: str) -> SignedIn:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return await sign_in(session, email=email, password=password, secret=SECRET, ttl=TTL)


async def test_sign_in_returns_the_user_and_a_token(org: tuple[Database, uuid.UUID]) -> None:
    result = await attempt(org, "ada@example.com", PASSWORD)
    assert result.user.email == "ada@example.com"
    assert result.user.roles == ["Admin"]
    assert result.token.payload.user_id == result.user.id


async def test_email_case_and_spaces_dont_matter(org: tuple[Database, uuid.UUID]) -> None:
    result = await attempt(org, "  ADA@example.COM ", PASSWORD)
    assert result.user.email == "ada@example.com"


async def test_an_email_is_normalised_the_same_way_when_created_and_when_signing_in(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        created = await create_user(
            session, email="  Grace@Example.COM  ", password=PASSWORD, roles=[Role.VIEWER]
        )
    assert created.email == "grace@example.com"
    for typed in ["grace@example.com", "GRACE@EXAMPLE.COM", "\tGrace@Example.com "]:
        assert (await attempt(org, typed, PASSWORD)).user.id == created.id


async def test_unknown_email_and_wrong_password_look_the_same(
    org: tuple[Database, uuid.UUID],
) -> None:
    with pytest.raises(InvalidCredentials) as unknown:
        await attempt(org, "nobody@example.com", PASSWORD)
    with pytest.raises(InvalidCredentials) as wrong:
        await attempt(org, "ada@example.com", "wrong horse battery")
    assert unknown.value.message == wrong.value.message


async def test_a_password_that_cannot_be_encoded_is_simply_wrong(
    org: tuple[Database, uuid.UUID],
) -> None:
    for email in ["ada@example.com", "nobody@example.com"]:
        with pytest.raises(InvalidCredentials):
            await attempt(org, email, "\ud800" * 12)


async def test_five_failures_lock_the_account_for_fifteen_minutes(
    org: tuple[Database, uuid.UUID], clock: list[datetime]
) -> None:
    for _ in range(MAX_FAILED_SIGNINS):
        with pytest.raises(InvalidCredentials):
            await attempt(org, "ada@example.com", "wrong horse battery")
    with pytest.raises(AccountLocked):
        await attempt(org, "ada@example.com", PASSWORD)
    clock[0] += LOCK_DURATION + timedelta(seconds=1)
    assert (await attempt(org, "ada@example.com", PASSWORD)).user.failed_signins == 0


async def test_a_success_resets_the_failure_count(org: tuple[Database, uuid.UUID]) -> None:
    for _ in range(MAX_FAILED_SIGNINS - 1):
        with pytest.raises(InvalidCredentials):
            await attempt(org, "ada@example.com", "wrong horse battery")
    await attempt(org, "ada@example.com", PASSWORD)
    with pytest.raises(InvalidCredentials):
        await attempt(org, "ada@example.com", "wrong horse battery")
    await attempt(org, "ada@example.com", PASSWORD)  # one failure, not five: not locked


async def test_only_a_successful_sign_in_is_kept_as_the_last_one(
    org: tuple[Database, uuid.UUID], clock: list[datetime]
) -> None:
    database, org_id = org
    with pytest.raises(InvalidCredentials):
        await attempt(org, "ada@example.com", "wrong horse battery")
    async with database.org_session(org_id) as session:
        ada = await session.scalar(select(User))
    assert ada is not None and ada.last_signin_at is None
    signed_in_at = clock[0]
    await attempt(org, "ada@example.com", PASSWORD)
    clock[0] += timedelta(minutes=5)
    with pytest.raises(InvalidCredentials):
        await attempt(org, "ada@example.com", "wrong horse battery")
    async with database.org_session(org_id) as session:
        ada = await session.get(User, ada.id)
    assert ada is not None and ada.last_signin_at == signed_in_at


async def test_wrong_guesses_sent_together_still_lock_the_account(
    org: tuple[Database, uuid.UUID],
) -> None:
    guesses = [attempt(org, "ada@example.com", "wrong horse battery") for _ in range(10)]
    outcomes = await asyncio.gather(*guesses, return_exceptions=True)
    assert all(isinstance(outcome, (InvalidCredentials, AccountLocked)) for outcome in outcomes)
    with pytest.raises(AccountLocked):
        await attempt(org, "ada@example.com", PASSWORD)


async def test_a_hash_with_older_parameters_is_upgraded_on_sign_in(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
    async with database.org_session(org_id) as session:
        user = await session.scalar(select(User))
        assert user is not None
        user.password_hash = weak
    assert needs_rehash(weak)
    result = await attempt(org, "ada@example.com", PASSWORD)
    assert result.user.password_hash != weak
    assert not needs_rehash(result.user.password_hash)
    assert verify_password(result.user.password_hash, PASSWORD)


async def test_a_signed_in_token_authenticates_until_signed_out(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    payload = (await attempt(org, "ada@example.com", PASSWORD)).token.payload
    async with database.org_session(org_id) as session:
        assert (await authenticate(session, payload)).email == "ada@example.com"
        await sign_out(session, payload)
    async with database.org_session(org_id) as session:
        with pytest.raises(NotAuthenticated):
            await authenticate(session, payload)


async def test_signing_out_twice_is_fine_and_the_token_stays_revoked(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    payload = (await attempt(org, "ada@example.com", PASSWORD)).token.payload
    for _ in range(2):
        async with database.org_session(org_id) as session:
            await sign_out(session, payload)
    async with database.org_session(org_id) as session:
        with pytest.raises(NotAuthenticated):
            await authenticate(session, payload)
        assert len((await session.scalars(select(RevokedToken))).all()) == 1


async def test_a_sign_out_that_loses_a_race_still_succeeds(
    org: tuple[Database, uuid.UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    database, org_id = org
    payload = (await attempt(org, "ada@example.com", PASSWORD)).token.payload
    async with database.org_session(org_id) as session:
        await sign_out(session, payload)  # the sign-out that wins the race

    monkeypatch.setattr("fource.identity.service._is_revoked", first_look_misses())
    async with database.org_session(org_id) as session:
        await sign_out(session, payload)
        assert len((await session.scalars(select(RevokedToken))).all()) == 1


async def test_a_sign_out_whose_ledger_entry_clashes_fails_and_leaves_the_token_valid(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    payload = (await attempt(org, "ada@example.com", PASSWORD)).token.payload
    async with database.engine.begin() as connection:  # the head falls behind its entries
        await connection.execute(text("UPDATE ledger_heads SET seq = seq - 1"))
    with pytest.raises(IntegrityError):
        async with database.org_session(org_id) as session:
            await sign_out(session, payload)
    async with database.org_session(org_id) as session:
        assert (await authenticate(session, payload)).email == "ada@example.com"
        assert (await session.scalars(select(RevokedToken))).all() == []


async def test_signing_out_stores_the_expiry_of_the_payload_read_from_the_token(
    org: tuple[Database, uuid.UUID],
) -> None:
    # The real clock: PyJWT reads the token's times against the system clock, not ours.
    database, org_id = org
    token = (await attempt(org, "ada@example.com", PASSWORD)).token.token
    payload = read_token(token, SECRET)
    async with database.org_session(org_id) as session:
        await sign_out(session, payload)
    async with database.org_session(org_id) as session:
        stored = await session.scalar(select(RevokedToken))
        assert stored is not None
        assert (stored.token_id, stored.expires_at) == (payload.token_id, payload.expires_at)
        with pytest.raises(NotAuthenticated):
            await authenticate(session, payload)


async def test_signing_out_forgets_revocations_that_have_expired(
    org: tuple[Database, uuid.UUID], clock: list[datetime]
) -> None:
    database, org_id = org
    user_id = (await attempt(org, "ada@example.com", PASSWORD)).user.id
    early = TokenPayload(user_id, org_id, new_id(), clock[0] + timedelta(hours=1))
    late = TokenPayload(user_id, org_id, new_id(), clock[0] + timedelta(hours=9))
    async with database.org_session(org_id) as session:
        await sign_out(session, early)
    clock[0] += timedelta(hours=2)
    async with database.org_session(org_id) as session:
        await sign_out(session, late)
    async with database.org_session(org_id) as session:
        kept = (await session.scalars(select(RevokedToken.token_id))).all()
    assert kept == [late.token_id]


async def test_a_deactivated_users_token_is_refused(org: tuple[Database, uuid.UUID]) -> None:
    database, org_id = org
    result = await attempt(org, "ada@example.com", PASSWORD)
    async with database.org_session(org_id) as session:
        user = await session.get(User, result.user.id)
        assert user is not None
        user.is_active = False
    async with database.org_session(org_id) as session:
        with pytest.raises(NotAuthenticated):
            await authenticate(session, result.token.payload)
    with pytest.raises(InvalidCredentials):
        await attempt(org, "ada@example.com", PASSWORD)


async def test_a_token_for_another_organisation_is_refused(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    payload = (await attempt(org, "ada@example.com", PASSWORD)).token.payload
    elsewhere = TokenPayload(payload.user_id, new_id(), payload.token_id, payload.expires_at)
    async with database.org_session(org_id) as session:
        with pytest.raises(NotAuthenticated):
            await authenticate(session, elsewhere)


async def test_emails_are_unique_and_must_look_like_emails(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        with pytest.raises(EmailTaken):
            await create_user(session, email="ADA@example.com", password=PASSWORD, roles=[])
    async with database.org_session(org_id) as session:
        with pytest.raises(EmailTaken):
            await create_user(session, email="  Ada@Example.com ", password=PASSWORD, roles=[])
    async with database.org_session(org_id) as session:
        with pytest.raises(InvalidEmail):
            await create_user(session, email="not-an-email", password=PASSWORD, roles=[])


@pytest.mark.parametrize(
    "address", ["\ud800@example.com", "a\x00@example.com"], ids=["surrogate", "nul"]
)
async def test_an_email_the_database_cannot_hold_is_no_email_and_no_user(
    org: tuple[Database, uuid.UUID], address: str
) -> None:
    database, org_id = org
    with pytest.raises(InvalidCredentials):
        await attempt(org, address, PASSWORD)
    async with database.org_session(org_id) as session:
        with pytest.raises(InvalidEmail):
            await create_user(session, email=address, password=PASSWORD, roles=[])


@pytest.mark.parametrize("name", ["\ud800", "a\x00b", "n" * 201], ids=["surrogate", "nul", "201"])
async def test_a_display_name_the_database_cannot_hold_is_refused(
    org: tuple[Database, uuid.UUID], name: str
) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        with pytest.raises(FourceError) as refused:
            await create_user(
                session, email="d@example.com", password=PASSWORD, roles=[], display_name=name
            )
    assert (refused.value.code, refused.value.status) == ("validation_failed", 422)


async def test_values_at_the_column_limits_are_kept_and_one_more_is_refused(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    longest = "e" * (320 - len("@example.com")) + "@example.com"
    async with database.org_session(org_id) as session:
        user = await create_user(
            session, email=longest, password=PASSWORD, roles=[], display_name="n" * 200
        )
        assert (len(user.email), len(user.display_name)) == (320, 200)
    async with database.org_session(org_id) as session:
        with pytest.raises(InvalidEmail):
            await create_user(session, email="e" + longest, password=PASSWORD, roles=[])


async def test_unknown_roles_are_refused(org: tuple[Database, uuid.UUID]) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        with pytest.raises(ValueError):
            await create_user(session, email="b@example.com", password=PASSWORD, roles=["Boss"])


async def test_skill_approver_is_the_eighth_role(org: tuple[Database, uuid.UUID]) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        user = await create_user(
            session, email="sam@example.com", password=PASSWORD, roles=["Skill Approver"]
        )
    assert user.roles == ["Skill Approver"]
    assert len(Role) == 8


async def test_everyone_in_the_organisation_is_listed_by_email_active_or_not_and_no_one_else(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    async with database.session() as session:
        other = Org(slug="other", name="Other")
        session.add(other)
        await session.commit()
    async with database.org_session(other.id) as session:
        await create_user(session, email="eve@example.com", password=PASSWORD, roles=[])
    async with database.org_session(org_id) as session:
        await create_user(session, email="zed@example.com", password=PASSWORD, roles=[])
        bea = await create_user(session, email="bea@example.com", password=PASSWORD, roles=[])
        bea.is_active = False
    async with database.org_session(org_id) as session:
        people = await list_users(session)
    assert [(person.email, person.is_active) for person in people] == [
        ("ada@example.com", True),
        ("bea@example.com", False),
        ("zed@example.com", True),
    ]


async def ledger(org: tuple[Database, uuid.UUID]) -> list[Entry]:
    database, org_id = org
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_creating_a_user_is_recorded(org: tuple[Database, uuid.UUID]) -> None:
    (created,) = await ledger(org)  # the fixture's user
    database, org_id = org
    async with database.org_session(org_id) as session:
        ada = await session.scalar(select(User).where(User.email == "ada@example.com"))
    assert ada is not None
    assert (created.type, created.actor) == (EntryType.USER_CREATE, "system")
    assert created.refs == {"user": str(ada.id), "roles": "Admin"}


async def test_signing_in_and_out_is_recorded_with_the_token(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    result = await attempt(org, "ada@example.com", PASSWORD)
    async with database.org_session(org_id) as session:
        await sign_out(session, result.token.payload)
    _, signed_in, signed_out = await ledger(org)
    refs = {"user": str(result.user.id), "token": str(result.token.payload.token_id)}
    assert (signed_in.type, signed_in.actor) == (EntryType.SIGNIN_SUCCESS, f"user:{result.user.id}")
    assert (signed_out.type, signed_out.refs) == (EntryType.SIGNOUT, refs)
    assert signed_in.refs == refs


async def test_an_unknown_email_is_recorded_only_as_its_hash(
    org: tuple[Database, uuid.UUID],
) -> None:
    with pytest.raises(InvalidCredentials):
        await attempt(org, " Nobody@Example.com", PASSWORD)
    failed = (await ledger(org))[-1]
    assert (failed.type, failed.actor, failed.refs) == (
        EntryType.SIGNIN_FAILURE,
        "anonymous",
        {"reason": "unknown_email"},
    )
    assert failed.inputs_sha256 == unknown_email_digest("nobody@example.com", SECRET)
    assert failed.inputs_sha256 == NOBODY_DIGEST
    assert failed.inputs_sha256 != sha256_hex(b"nobody@example.com")
    assert "nobody" not in str([entry.to_dict() for entry in await ledger(org)])


def test_the_unknown_email_digest_is_a_keyed_hash_of_the_normalised_address() -> None:
    digest = unknown_email_digest("nobody@example.com", SECRET)
    assert digest == NOBODY_DIGEST
    assert digest == unknown_email_digest("nobody@example.com", SECRET)
    assert digest != unknown_email_digest("nobody@example.com", "t" * 40)
    assert digest != unknown_email_digest("somebody@example.com", SECRET)
    assert digest == unknown_email_digest("  Nobody@Example.COM\n", SECRET)
    assert digest != sha256_hex(b"nobody@example.com")


async def test_failures_and_the_lockout_are_recorded(
    org: tuple[Database, uuid.UUID], clock: list[datetime]
) -> None:
    for _ in range(MAX_FAILED_SIGNINS):
        with pytest.raises(InvalidCredentials):
            await attempt(org, "ada@example.com", "wrong horse battery")
    with pytest.raises(AccountLocked):
        await attempt(org, "ada@example.com", PASSWORD)
    entries = (await ledger(org))[1:]
    assert [(e.type, e.refs.get("reason")) for e in entries] == [
        *[(EntryType.SIGNIN_FAILURE, "wrong_password")] * MAX_FAILED_SIGNINS,
        (EntryType.LOCKOUT, None),
        (EntryType.SIGNIN_FAILURE, "locked"),
    ]
    assert entries[MAX_FAILED_SIGNINS].refs["until"] == "2026-10-12T09:15:00.000Z"


async def test_an_inactive_users_failed_sign_in_is_recorded_with_the_user(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        user = await session.scalar(select(User).where(User.email == "ada@example.com"))
        assert user is not None
        user.is_active = False
        user_id = user.id
    with pytest.raises(InvalidCredentials):
        await attempt(org, "ada@example.com", PASSWORD)
    failed = (await ledger(org))[-1]
    assert (failed.type, failed.actor, failed.inputs_sha256) == (
        EntryType.SIGNIN_FAILURE,
        "anonymous",
        None,
    )
    assert failed.refs == {"reason": "inactive", "user": str(user_id)}


async def test_a_sign_out_that_loses_the_race_records_nothing(
    org: tuple[Database, uuid.UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    database, org_id = org
    payload = (await attempt(org, "ada@example.com", PASSWORD)).token.payload
    async with database.org_session(org_id) as session:
        await sign_out(session, payload)

    monkeypatch.setattr("fource.identity.service._is_revoked", first_look_misses())
    async with database.org_session(org_id) as session:
        await sign_out(session, payload)
    types = [entry.type for entry in await ledger(org)]
    assert types.count(EntryType.SIGNOUT) == 1


async def test_a_failed_action_leaves_no_entry(org: tuple[Database, uuid.UUID]) -> None:
    database, org_id = org
    with pytest.raises(LookupError):
        async with database.org_session(org_id) as session:
            await create_user(session, email="grace@example.com", password=PASSWORD, roles=[])
            raise LookupError("something after the user was added failed")
    assert len(await ledger(org)) == 1


async def test_the_identity_entries_form_a_valid_chain(org: tuple[Database, uuid.UUID]) -> None:
    with pytest.raises(InvalidCredentials):
        await attempt(org, "ada@example.com", "wrong horse battery")
    await attempt(org, "ada@example.com", PASSWORD)
    database, org_id = org
    async with database.org_session(org_id) as session:
        assert (await verify_ledger(session)).complete


async def test_a_throttled_address_is_recorded_only_as_a_keyed_hash(
    org: tuple[Database, uuid.UUID], clock: list[datetime]
) -> None:
    database, org_id = org
    until = clock[0] + timedelta(seconds=42)
    async with database.org_session(org_id) as session:
        await record_throttled(session, address="10.0.0.7", secret=SECRET, limit=30, until=until)
    throttled = (await ledger(org))[-1]
    assert (throttled.type, throttled.actor, throttled.refs) == (
        EntryType.SIGNIN_THROTTLED,
        "anonymous",
        {"limit": "30", "until": "2026-10-12T09:00:42.000Z"},
    )
    assert throttled.inputs_sha256 == client_address_digest("10.0.0.7", SECRET) == ADDRESS_DIGEST
    assert "10.0.0.7" not in str(throttled.to_dict())


def test_an_address_digest_never_matches_an_email_digest() -> None:
    text = "nobody@example.com"
    assert client_address_digest(text, SECRET) != unknown_email_digest(text, SECRET)


async def test_creating_a_user_records_who_did_it_and_how(
    org: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        grace = await create_user(
            session,
            email="grace@example.com",
            password=PASSWORD,
            roles=[],
            actor=None,
            via="signup",
        )
    created = (await ledger(org))[-1]
    assert (created.type, created.actor) == (EntryType.USER_CREATE, f"user:{grace.id}")
    assert created.refs == {"user": str(grace.id), "roles": "", "via": "signup"}


async def test_a_new_user_is_signed_in_without_their_password_again(
    org: tuple[Database, uuid.UUID], clock: list[datetime]
) -> None:
    database, org_id = org
    async with database.org_session(org_id) as session:
        grace = await create_user(
            session, email="grace@example.com", password=PASSWORD, roles=[], actor=None
        )
        result = await start_session(session, grace, secret=SECRET, ttl=TTL)
    assert result.user.id == grace.id and result.user.last_signin_at == clock[0]
    assert result.token.payload.user_id == grace.id
    signed_in = (await ledger(org))[-1]
    assert (signed_in.type, signed_in.actor) == (EntryType.SIGNIN_SUCCESS, f"user:{grace.id}")
    assert signed_in.refs == {"user": str(grace.id), "token": str(result.token.payload.token_id)}


def first_email_look_misses() -> Callable[[AsyncSession, str], Awaitable[bool]]:
    """A stand-in for the email check of a sign-up that raced another: its look came before
    the other committed, so only the database's unique constraint can catch it."""
    looks = 0

    async def taken(session: AsyncSession, address: str) -> bool:
        nonlocal looks
        looks += 1
        if looks == 1:
            return False
        return await session.scalar(select(User.id).where(User.email == address)) is not None

    return taken


async def test_an_email_taken_by_a_racing_insert_is_email_taken(
    org: tuple[Database, uuid.UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    database, org_id = org
    monkeypatch.setattr("fource.identity.service._email_taken", first_email_look_misses())
    async with database.org_session(org_id) as session:
        with pytest.raises(EmailTaken):
            await create_user(session, email="ADA@example.com", password=PASSWORD, roles=[])
        grace = await create_user(session, email="grace@example.com", password=PASSWORD, roles=[])
    assert [entry.refs["user"] for entry in await ledger(org)][-1] == str(grace.id)
    assert len(await ledger(org)) == 2  # the fixture's user and grace: the clash left nothing


async def test_a_clash_that_is_not_the_email_stays_an_integrity_error(
    org: tuple[Database, uuid.UUID],
) -> None:
    """After a failed insert create_user looks again and says email_taken only when the email
    is now taken; any other clash, here an organisation that doesn't exist, stays."""
    database, _ = org
    with pytest.raises(IntegrityError):
        async with database.org_session(uuid.uuid4()) as session:
            await create_user(session, email="grace@example.com", password=PASSWORD, roles=[])
