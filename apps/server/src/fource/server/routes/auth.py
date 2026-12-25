import math
import re
import secrets
import uuid
from collections.abc import Awaitable, Callable, Generator
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import NamedTuple

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import now
from fource.db import column_missing, table_missing
from fource.identity import (
    MAX_PASSWORD_LENGTH,
    User,
    record_throttled,
    sign_in,
    sign_out,
    sign_up,
)
from fource.identity import SignedIn as SignInResult
from fource.live import LiveUnavailable
from fource.server.deps import (
    CSRF_COOKIE,
    TOKEN_COOKIE,
    SignedIn,
    database_of,
    live_of,
    settings_of,
)
from fource.server.errors import RateLimited, RateLimitUnavailable, SetupIncomplete, declared

router = APIRouter(prefix="/api/auth", tags=["auth"])
SIGNIN_WINDOW = timedelta(minutes=1)
_NOT_IN_A_KEY = re.compile(r"[^A-Za-z0-9_.:-]")
_NOT_SET_UP = "The database isn't set up yet: run `just migrate`."


class SignInRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class SignUpRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    name: str = Field(default="", max_length=200)


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    roles: list[str]
    org: str


class SignInOut(BaseModel):
    user: UserOut
    token: str
    expires_at: datetime


def user_out(user: User, org: str) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        roles=list(user.roles),
        org=org,
    )


# What a sign-in, a setup or a sign-up does in its organisation session: (session, secret, ttl).
SignInAction = Callable[[AsyncSession, str, timedelta], Awaitable[SignInResult]]


class Refusals(NamedTuple):
    """What a form says when the rate limit refuses it: over the limit all three forms say the
    same; when the limit can't be checked, each says what is paused (ADR-0048, point 10)."""

    over_the_limit: str
    unavailable: str


SIGN_IN_REFUSALS = Refusals(
    "Too many sign-in attempts from this address. Try again in a minute.",
    "Signing in is paused: the server can't check its rate limit. Try again in a minute.",
)
SIGN_UP_REFUSALS = Refusals(
    "Too many attempts from this address. Try again in a minute.",
    "Signing up is paused: the server can't check its rate limit. Try again in a minute.",
)


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@contextmanager
def migrated() -> Generator[None]:
    """Turns a database that isn't migrated, or not as far as this version needs (a table or a
    column it reads or writes is missing), into 503 setup_incomplete. An unreachable database
    stays a plain 500."""
    try:
        yield
    except (OperationalError, ProgrammingError) as error:
        if not (table_missing(error) or column_missing(error)):
            raise
        raise SetupIncomplete(_NOT_SET_UP) from error


async def organisation(request: Request) -> uuid.UUID:
    """FOURCE_ORG's id; 503 setup_incomplete until `just migrate` has made it."""
    org_id = await database_of(request).org_id(settings_of(request).org)
    if org_id is None:
        raise SetupIncomplete(_NOT_SET_UP)
    return org_id


async def _count_attempt(request: Request, org_id: uuid.UUID, refusals: Refusals) -> None:
    """Counts a sign-in, a setup or a sign-up against its client address before any password or
    code is checked or anything is written (ADR-0026): the three share one budget, so switching
    forms buys no more tries. Over the limit: 429. The attempt that first goes over records the
    throttling in the ledger, once per window. Redis down: 503, because a limit that can't be
    checked is not a pass. The per-account lockout still applies to every attempt let through."""
    settings, database = settings_of(request), database_of(request)
    address = client_address(request)
    key = "signin:" + _NOT_IN_A_KEY.sub("_", address)[:150]
    limit = settings.signin_attempts_per_minute
    try:
        hit = await live_of(request).limits.hit(org_id, key, limit=limit, window=SIGNIN_WINDOW)
    except LiveUnavailable as error:
        raise RateLimitUnavailable(refusals.unavailable) from error
    if hit.allowed:
        return
    if hit.count == limit + 1:
        async with database.org_session(org_id) as session:
            await record_throttled(
                session,
                address=address,
                secret=settings.secret_key.get_secret_value(),
                limit=limit,
                until=now() + hit.retry_after,
            )
    wait = max(1, math.ceil(hit.retry_after.total_seconds()))
    raise RateLimited(refusals.over_the_limit, retry_after=wait)


async def run_sign_in(
    request: Request, response: Response, act: SignInAction, refusals: Refusals
) -> SignInOut:
    """What sign-in, setup and sign-up share: the attempt counted against the client address,
    `act` in an organisation session, then the two cookies and the answer."""
    settings, database = settings_of(request), database_of(request)
    ttl = timedelta(minutes=settings.token_ttl_minutes)
    with migrated():
        org_id = await organisation(request)
        await _count_attempt(request, org_id, refusals)
        async with database.org_session(org_id) as session:
            result = await act(session, settings.secret_key.get_secret_value(), ttl)
    secure = request.url.scheme == "https"
    seconds = int(ttl.total_seconds())
    response.set_cookie(
        TOKEN_COOKIE,
        result.token.token,
        max_age=seconds,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        secrets.token_urlsafe(32),
        max_age=seconds,
        secure=secure,
        samesite="strict",
        path="/",
    )
    return SignInOut(
        user=user_out(result.user, settings.org),
        token=result.token.token,
        expires_at=result.token.payload.expires_at,
    )


@router.post("/signin", response_model=SignInOut, responses=declared(401, 422, 423, 429, 503))
async def sign_in_route(body: SignInRequest, request: Request, response: Response) -> SignInOut:
    async def act(session: AsyncSession, secret: str, ttl: timedelta) -> SignInResult:
        return await sign_in(
            session, email=body.email, password=body.password, secret=secret, ttl=ttl
        )

    return await run_sign_in(request, response, act, SIGN_IN_REFUSALS)


@router.post("/signup", response_model=SignInOut, responses=declared(403, 409, 422, 429, 503))
async def sign_up_route(body: SignUpRequest, request: Request, response: Response) -> SignInOut:
    """Asks for an account: it has no role until an admin approves it (FOURCE_SIGNUP)."""
    allowed = settings_of(request).signup == "approval"

    async def act(session: AsyncSession, secret: str, ttl: timedelta) -> SignInResult:
        return await sign_up(
            session,
            email=body.email,
            password=body.password,
            display_name=body.name,
            secret=secret,
            ttl=ttl,
            address=client_address(request),
            allowed=allowed,
        )

    return await run_sign_in(request, response, act, SIGN_UP_REFUSALS)


@router.get("/session", response_model=UserOut, responses=declared(401, 503))
async def session_route(auth: SignedIn, request: Request) -> UserOut:
    return user_out(auth.user, settings_of(request).org)


@router.post("/signout", status_code=204, responses=declared(401, 403, 503))
async def sign_out_route(auth: SignedIn, request: Request) -> Response:
    async with database_of(request).org_session(auth.payload.org_id) as session:
        await sign_out(session, auth.payload)
    response = Response(status_code=204)
    response.delete_cookie(TOKEN_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response
