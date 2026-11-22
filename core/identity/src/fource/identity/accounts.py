from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from fource.identity.errors import EmailTaken, SetupNeeded, SignupClosed
from fource.identity.first_run import setup_open
from fource.identity.service import (
    SignedIn,
    client_address_digest,
    create_user,
    start_session,
    user_by_email,
)
from fource.ledger import ANONYMOUS, EntryType, append


async def sign_up(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    display_name: str,
    secret: str,
    ttl: timedelta,
    address: str,
    allowed: bool,
) -> SignedIn:
    """Makes an account with no role, waiting for an admin to approve it, and signs its owner
    in. `allowed` is whether the server takes sign-ups (FOURCE_SIGNUP). Refused while setup is
    open, so the first account is always the admin. A refusal (sign-up off, setup needed, the
    email taken) writes identity.signup.refused and commits it before raising, so call it in a
    session that holds nothing else."""
    if not allowed:
        await _refuse(session, "signup_closed", email, address, secret)
        raise SignupClosed("This server doesn't take sign-ups. Ask an admin for an account.")
    if await setup_open(session):
        await _refuse(session, "setup_needed", email, address, secret)
        raise SetupNeeded("This server has no account yet. Set it up with its setup code first.")
    try:
        user = await create_user(
            session,
            email=email,
            password=password,
            roles=[],
            display_name=display_name,
            actor=None,
            via="signup",
        )
    except EmailTaken:
        await _refuse(session, "email_taken", email, address, secret)
        raise
    return await start_session(session, user, secret=secret, ttl=ttl)


async def _refuse(
    session: AsyncSession, reason: str, email: str, address: str, secret: str
) -> None:
    """Records a refused sign-up, with the account when the email has one, and commits it: the
    organisation session rolls back on the error raised next."""
    refs = {"reason": reason}
    known = await user_by_email(session, email)
    if known is not None:
        refs["user"] = str(known.id)
    digest = client_address_digest(address, secret)
    await append(
        session, EntryType.SIGNUP_REFUSED, actor=ANONYMOUS, refs=refs, inputs_sha256=digest
    )
    await session.commit()
