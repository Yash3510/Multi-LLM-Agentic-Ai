import hmac
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import lock_org, org_of
from fource.identity.errors import SetupCodeWrong, SetupDone
from fource.identity.models import User
from fource.identity.roles import Role
from fource.identity.service import (
    SignedIn,
    client_address_digest,
    create_user,
    keyed_digest,
    start_session,
)
from fource.ledger import ANONYMOUS, EntryType, append

# Crockford's base32: digits and capitals without I, L, O and U, so no two look alike.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_ALIASES = str.maketrans({"O": "0", "I": "1", "L": "1"})
_SETUP_CODE_CONTEXT = b"4ce-setup-code-v1"


def setup_code(secret: str, org_id: uuid.UUID) -> str:
    """The organisation's setup code: the first 80 bits of HMAC-SHA256 over its id, keyed from
    FOURCE_SECRET_KEY for this one purpose, as four groups of four Crockford characters
    (`7KQ2-M9XD-…`). Every process of an installation derives the same code and nothing is
    stored; rotating the secret changes it."""
    number = int(keyed_digest(str(org_id), secret, _SETUP_CODE_CONTEXT)[:20], 16)
    chars = "".join(_ALPHABET[(number >> (75 - 5 * place)) & 31] for place in range(16))
    return "-".join(chars[start : start + 4] for start in range(0, 16, 4))


def setup_code_matches(entered: str, secret: str, org_id: uuid.UUID) -> bool:
    """Whether `entered` is the setup code once it is normalised as a code copied by hand
    would need: every space and hyphen (-) dropped, upper-cased, O read as 0 and I and L as 1. The
    comparison takes the same time wherever the two differ, and no text makes it raise."""
    kept = "".join(char for char in entered if not char.isspace() and char != "-")
    normalised = kept.upper().translate(_ALIASES)
    expected = setup_code(secret, org_id).replace("-", "")
    return hmac.compare_digest(normalised.encode("utf-8", "surrogatepass"), expected.encode())


async def setup_open(session: AsyncSession) -> bool:
    """Whether the session's organisation has no user at all, active or not. Setup is open
    until then and closed for good once any user exists, however it was made."""
    return await session.scalar(select(User.id).limit(1)) is None


async def set_up(
    session: AsyncSession,
    *,
    code: str,
    email: str,
    password: str,
    display_name: str,
    secret: str,
    ttl: timedelta,
    address: str,
) -> SignedIn:
    """Makes the organisation's first user, an Admin, and signs them in, if `code` is its
    setup code. It holds the organisation's lock from the first statement, so of two setups
    at once one makes the admin and the other gets SetupDone. A wrong code writes
    identity.setup.refused, with the client address only as its keyed hash, and commits it
    before raising, so call it in a session that holds nothing else."""
    await lock_org(session)
    if not await setup_open(session):
        raise SetupDone("This server is already set up. Sign in instead.")
    if not setup_code_matches(code, secret, org_of(session)):
        digest = client_address_digest(address, secret)
        await append(session, EntryType.SETUP_REFUSED, actor=ANONYMOUS, inputs_sha256=digest)
        await session.commit()  # the entry must survive the error raised next
        raise SetupCodeWrong("That setup code is wrong. Copy it again from the server's console.")
    user = await create_user(
        session,
        email=email,
        password=password,
        roles=[Role.ADMIN],
        display_name=display_name,
        actor=None,
        via="setup",
    )
    return await start_session(session, user, secret=secret, ttl=ttl)
