from datetime import timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from fource.identity import MAX_PASSWORD_LENGTH, org_signup, set_up, setup_open
from fource.identity import SignedIn as SignInResult
from fource.server.deps import database_of, settings_of
from fource.server.errors import declared
from fource.server.routes.auth import (
    Refusals,
    SignInOut,
    client_address,
    migrated,
    organisation,
    run_sign_in,
)

router = APIRouter(prefix="/api/setup", tags=["setup"])
SETUP_REFUSALS = Refusals(
    "Too many attempts from this address. Try again in a minute.",
    "Setup is paused: the server can't check its rate limit. Try again in a minute.",
)


class SetupState(BaseModel):
    first_account: bool
    sign_up: bool


class SetupRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    name: str = Field(default="", max_length=200)


@router.get("", response_model=SetupState, responses=declared(503))
async def setup_state_route(request: Request) -> SetupState:
    """Whether the server still needs its first account, and whether to offer sign-up:
    FOURCE_SIGNUP and the organisation's switch are approval and the first account exists."""
    with migrated():
        org_id = await organisation(request)
        async with database_of(request).org_session(org_id) as session:
            first = await setup_open(session)
            switch = await org_signup(session)
    offered = settings_of(request).signup == "approval" and switch == "approval"
    return SetupState(first_account=first, sign_up=offered and not first)


@router.post("", response_model=SignInOut, responses=declared(403, 409, 422, 429, 503))
async def set_up_route(body: SetupRequest, request: Request, response: Response) -> SignInOut:
    """Makes the first account, an Admin, with the setup code from the server's console."""

    async def act(session: AsyncSession, secret: str, ttl: timedelta) -> SignInResult:
        return await set_up(
            session,
            code=body.code,
            email=body.email,
            password=body.password,
            display_name=body.name,
            secret=secret,
            ttl=ttl,
            address=client_address(request),
        )

    return await run_sign_in(request, response, act, SETUP_REFUSALS)
