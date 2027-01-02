import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.exc import OperationalError, ProgrammingError

from fource.common import Settings
from fource.db import Database, column_missing, table_missing
from fource.identity import (
    Forbidden,
    NotAuthenticated,
    Role,
    TokenPayload,
    User,
    authenticate,
    read_token,
)
from fource.knowledge import Scanner
from fource.live import Live
from fource.models import Gateway
from fource.packs import PackChecks
from fource.server.errors import ApprovalPending, CsrfFailed, SetupIncomplete
from fource.storage import Storage

TOKEN_COOKIE = "fource_token"
CSRF_COOKIE = "fource_csrf"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def settings_of(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def database_of(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def live_of(request: Request) -> Live:
    live: Live = request.app.state.live
    return live


def models_of(request: Request) -> Gateway:
    models: Gateway = request.app.state.models
    return models


def pack_checks_of(request: Request) -> PackChecks:
    checks: PackChecks = request.app.state.packs
    return checks


def scanner_of(request: Request) -> Scanner:
    scanner: Scanner = request.app.state.scanner
    return scanner


def storage_of(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


def token_of(request: Request) -> str:
    """The bearer token, or the cookie one; a cookie can't change anything without CSRF."""
    header = request.headers.get("authorization", "")
    if header[:7].lower() == "bearer ":
        return header[7:].strip()
    token = request.cookies.get(TOKEN_COOKIE, "")
    if token and request.method not in SAFE_METHODS:
        sent = request.headers.get(CSRF_HEADER, "")
        expected = request.cookies.get(CSRF_COOKIE, "")
        # As bytes: compare_digest raises TypeError for non-ASCII str, and a header can hold any.
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            raise CsrfFailed("Reload the page and try again.")
    if not token:
        raise NotAuthenticated("Sign in first.")
    return token


@dataclass(frozen=True)
class Auth:
    user: User
    payload: TokenPayload


async def signed_in(request: Request) -> Auth:
    """The signed-in user, checked against the database on every request (ADR-0038). A database
    not migrated as far as this version needs answers setup_incomplete, as sign-in does; an
    unreachable database stays a plain 500."""
    token = token_of(request)
    payload = read_token(token, settings_of(request).secret_key.get_secret_value())
    try:
        async with database_of(request).org_session(payload.org_id) as session:
            user = await authenticate(session, payload)
    except (OperationalError, ProgrammingError) as error:
        if not (table_missing(error) or column_missing(error)):
            raise
        raise SetupIncomplete("The database isn't set up yet: run `just migrate`.") from error
    return Auth(user=user, payload=payload)


SignedIn = Annotated[Auth, Depends(signed_in)]


async def approved(auth: SignedIn) -> Auth:
    """Signed in to an approved account, one with at least one role. Of the signed-in
    endpoints, a waiting account may only read its own session and sign out: every other one
    takes this, `requires` or `requires_any`, and answers it 403 approval_pending
    (ADR-0048, point 6)."""
    if not auth.user.roles:
        raise ApprovalPending("An admin hasn't approved this account yet.")
    return auth


Approved = Annotated[Auth, Depends(approved)]


def requires(role: Role) -> Callable[[Auth], Awaitable[Auth]]:
    """A dependency for a route only `role` may use: the signed-in, approved user, or 403
    forbidden naming the role. The roles come from the database on this request
    (ADR-0038), and the check runs before the route reads any data."""

    async def guard(auth: Approved) -> Auth:
        if role not in auth.user.roles:
            raise Forbidden(f"This needs the {role.value} role.", role=role.value)
        return auth

    return guard


def requires_any(*roles: Role) -> Callable[[Auth], Awaitable[Auth]]:
    """As `requires`, for a route any one of `roles` may use; the 403 names them all."""

    async def guard(auth: Approved) -> Auth:
        if not any(role in auth.user.roles for role in roles):
            either = " or ".join(role.value for role in roles)
            named = ", ".join(role.value for role in roles)
            raise Forbidden(f"This needs the {either} role.", role=named)
        return auth

    return guard
