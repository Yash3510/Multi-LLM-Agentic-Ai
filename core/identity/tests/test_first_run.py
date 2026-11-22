import re
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest

from fource.db import Base, Database, Org
from fource.identity import (
    SignedIn,
    create_user,
    set_up,
    setup_code,
    setup_code_matches,
    setup_open,
)
from fource.ledger import Entry, EntryType, read_entries

pytestmark = pytest.mark.anyio
SECRET = "s" * 40
PASSWORD = "correct horse battery"
TTL = timedelta(hours=8)
ADDRESS = "10.0.0.7"
ORG = uuid.UUID("0192f5a0-0000-7000-8000-000000000003")
# The first 80 bits of HMAC-SHA256 over str(ORG), under a key that is itself the HMAC-SHA256
# of SECRET over b"4ce-setup-code-v1", in Crockford's base32; computed once with the standard
# library.
CODE = "DVH1-0WEJ-5X1T-9R70"
CROCKFORD = re.compile(r"[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){3}")


def test_the_setup_code_is_four_groups_of_four_from_crockfords_alphabet() -> None:
    code = setup_code(SECRET, ORG)
    assert code == CODE
    assert CROCKFORD.fullmatch(code)


def test_the_setup_code_depends_on_the_secret_and_the_organisation() -> None:
    assert setup_code(SECRET, ORG) == setup_code(SECRET, ORG)
    assert setup_code("t" * 40, ORG) == "PMRX-WJSG-2AY7-KY0A"
    assert setup_code(SECRET, uuid.UUID("0192f5a0-0000-7000-8000-000000000001")) != CODE


@pytest.mark.parametrize(
    "entered",
    [
        CODE,
        CODE.lower(),
        CODE.replace("-", ""),
        CODE.replace("-", " "),
        " DVH1 0WEJ-5X1T 9R70 ",
        CODE.replace("0", "O"),
        CODE.replace("0", "o").replace("1", "I"),
        CODE.replace("1", "l").lower(),
        CODE.replace("1", "L"),
    ],
)
def test_a_setup_code_copied_by_hand_still_matches(entered: str) -> None:
    assert setup_code_matches(entered, SECRET, ORG)


@pytest.mark.parametrize(
    "entered",
    [
        "",
        "DVH1-0WEJ-5X1T-9R71",
        "DVH1-0WEJ-5X1T",
        CODE + "0",
        "PMRX-WJSG-2AY7-KY0A",
        "U" * 16,
        "\ud800" * 16,
        "a\x00b",
        "\u00df" * 16,
    ],
    ids=["empty", "one-off", "short", "long", "other-secret", "u", "surrogate", "nul", "eszett"],
)
def test_any_other_text_is_not_the_setup_code_and_never_raises(entered: str) -> None:
    assert not setup_code_matches(entered, SECRET, ORG)


@pytest.mark.parametrize(
    "entered",
    [CODE + "\n", "\t" + CODE, CODE.replace("-", "\u00a0"), "\u2003" + CODE.lower() + "\r\n"],
    ids=["newline", "tab", "no-break-space", "em-space"],
)
def test_a_setup_code_pasted_with_other_spaces_still_matches(entered: str) -> None:
    assert setup_code_matches(entered, SECRET, ORG)


@pytest.fixture
async def fresh(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID]]:
    """An organisation with no user yet, so setup is open."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'setup.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session() as session:
        row = Org(slug="default", name="Default")
        session.add(row)
        await session.commit()
    yield database, row.id
    await database.dispose()


async def set_up_with(
    fresh: tuple[Database, uuid.UUID],
    code: str | None = None,
    email: str = "ada@example.com",
    password: str = PASSWORD,
) -> SignedIn:
    database, org_id = fresh
    async with database.org_session(org_id) as session:
        return await set_up(
            session,
            code=setup_code(SECRET, org_id) if code is None else code,
            email=email,
            password=password,
            display_name="Ada",
            secret=SECRET,
            ttl=TTL,
            address=ADDRESS,
        )


async def entries(fresh: tuple[Database, uuid.UUID]) -> list[Entry]:
    database, org_id = fresh
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def is_open(fresh: tuple[Database, uuid.UUID]) -> bool:
    database, org_id = fresh
    async with database.org_session(org_id) as session:
        return await setup_open(session)


async def test_setup_is_open_until_any_user_exists_active_or_not(
    fresh: tuple[Database, uuid.UUID],
) -> None:
    database, org_id = fresh
    assert await is_open(fresh)
    async with database.org_session(org_id) as session:
        user = await create_user(session, email="old@example.com", password=PASSWORD, roles=[])
        user.is_active = False
    assert not await is_open(fresh)


async def test_setup_makes_the_first_admin_and_signs_them_in(
    fresh: tuple[Database, uuid.UUID],
) -> None:
    result = await set_up_with(fresh)
    admin = result.user
    assert (admin.email, admin.display_name, admin.roles) == ("ada@example.com", "Ada", ["Admin"])
    assert admin.last_signin_at is not None and result.token.payload.user_id == admin.id
    created, signed_in = await entries(fresh)
    assert (created.type, created.actor) == (EntryType.USER_CREATE, f"user:{admin.id}")
    assert created.refs == {"user": str(admin.id), "roles": "Admin", "via": "setup"}
    assert (signed_in.type, signed_in.actor) == (EntryType.SIGNIN_SUCCESS, f"user:{admin.id}")
    assert signed_in.refs == {"user": str(admin.id), "token": str(result.token.payload.token_id)}
    assert not await is_open(fresh)
