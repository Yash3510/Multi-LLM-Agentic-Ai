import uuid
from collections.abc import Iterable
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import lock_org
from fource.identity.errors import (
    EmailTaken,
    Forbidden,
    LastAdmin,
    SetupNeeded,
    SignupClosed,
    UserNotFound,
)
from fource.identity.first_run import setup_open
from fource.identity.models import OrgSettings, Signup, User
from fource.identity.roles import Role
from fource.identity.service import (
    SignedIn,
    client_address_digest,
    create_user,
    start_session,
    user_by_email,
)
from fource.ledger import ANONYMOUS, SYSTEM, EntryType, append, user_actor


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
    # Both must take sign-ups: the server (FOURCE_SIGNUP) and the organisation (set_signup).
    if not allowed or await org_signup(session) != "approval":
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


async def set_roles(
    session: AsyncSession,
    user_id: uuid.UUID,
    roles: Iterable[Role | str],
    *,
    by: uuid.UUID | None,
) -> User:
    """Sets a person's roles, each once in the eight's order, and writes config.change, unless
    those are already the roles stored (ADR-0048, point 9). Under the organisation lock, so role
    changes take turns: the acting Admin `by` is read again there and must still be an active
    Admin (forbidden), the person is read afresh, and no change may leave the organisation
    without an active Admin (last_admin). `by` is None for the command line, which has no
    acting Admin to check; the entry's actor is then `system`."""
    wanted = {Role(role) for role in roles}  # ValueError for a role that doesn't exist
    granted = [role.value for role in Role if role in wanted]
    await lock_org(session)
    if by is not None:
        acting = await session.get(User, by, populate_existing=True)
        if acting is None or not acting.is_active or Role.ADMIN not in acting.roles:
            raise Forbidden(f"This needs the {Role.ADMIN.value} role.", role=Role.ADMIN.value)
    user = await session.get(User, user_id, populate_existing=True)
    if user is None:
        raise UserNotFound("There's no such person in this organisation.")
    if granted == user.roles:
        return user
    losing = Role.ADMIN in user.roles and Role.ADMIN not in granted
    if losing and user.is_active and not await _another_active_admin(session, user.id):
        raise LastAdmin("That would leave no active Admin. Make someone else an Admin first.")
    user.roles = granted
    refs = {"user": str(user.id), "field": "roles", "value": ",".join(granted)}
    actor = SYSTEM if by is None else user_actor(by)
    await append(session, EntryType.CONFIG_CHANGE, actor=actor, refs=refs)
    return user


async def _another_active_admin(session: AsyncSession, user_id: uuid.UUID) -> bool:
    others = await session.scalars(select(User.roles).where(User.is_active, User.id != user_id))
    return any(Role.ADMIN in held for held in others)


async def org_signup(session: AsyncSession) -> Signup:
    """The organisation's own sign-up switch: `approval` until an Admin turns it `off`.
    Sign-up needs it and FOURCE_SIGNUP both to be `approval`."""
    return "off" if await session.scalar(select(OrgSettings.signup)) == "off" else "approval"


async def set_signup(session: AsyncSession, value: Signup, *, by: uuid.UUID) -> Signup:
    """Sets the organisation's sign-up switch under the organisation lock, for the Admin `by`,
    read afresh once the lock is held, as a role change does (Forbidden if no longer an active
    Admin). A change writes config.change with refs `field` (`signup`) and the new value;
    setting the value it already has writes nothing."""
    await lock_org(session)
    acting = await session.get(User, by, populate_existing=True)
    if acting is None or not acting.is_active or Role.ADMIN not in acting.roles:
        raise Forbidden(f"This needs the {Role.ADMIN.value} role.", role=Role.ADMIN.value)
    row = await session.scalar(select(OrgSettings))
    if (row.signup if row is not None else "approval") == value:
        return value
    if row is None:
        session.add(OrgSettings(signup=value))
    else:
        row.signup = value
    refs = {"field": "signup", "value": value}
    await append(session, EntryType.CONFIG_CHANGE, actor=user_actor(by), refs=refs)
    return value
