import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from fource.common import now
from fource.identity import Role, User, list_users, set_roles
from fource.server.deps import Auth, database_of, requires, settings_of
from fource.server.errors import declared
from fource.server.routes.auth import UserOut

router = APIRouter(prefix="/api/admin", tags=["admin"])
Admin = Annotated[Auth, Depends(requires(Role.ADMIN))]


class PersonOut(UserOut):
    """A person as an Admin sees them: the session's fields and the account's state."""

    is_active: bool
    locked_until: datetime | None
    last_signin_at: datetime | None
    created_at: datetime


def person_out(user: User, org: str, at: datetime) -> PersonOut:
    # A lockout that has run out stays stored until the next sign-in clears it; it isn't one.
    locked = user.locked_until if user.locked_until and user.locked_until > at else None
    return PersonOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        roles=list(user.roles),
        org=org,
        is_active=user.is_active,
        locked_until=locked,
        last_signin_at=user.last_signin_at,
        created_at=user.created_at,
    )


@router.get("/users", response_model=list[PersonOut], responses=declared(401, 403, 503))
async def list_users_route(auth: Admin, request: Request) -> list[PersonOut]:
    """Everyone in the organisation: the signed-in Admin first, then by email."""
    async with database_of(request).org_session(auth.payload.org_id) as session:
        users = await list_users(session)
    users.sort(key=lambda user: user.id != auth.user.id)  # stable, so the rest stay by email
    org, at = settings_of(request).org, now()
    return [person_out(user, org, at) for user in users]


class RolesIn(BaseModel):
    roles: list[Role]


@router.patch(
    "/users/{user_id}", response_model=PersonOut, responses=declared(401, 403, 404, 409, 422, 503)
)
async def set_roles_route(
    user_id: uuid.UUID, body: RolesIn, auth: Admin, request: Request
) -> PersonOut:
    """Sets someone's roles (ADR-0048, point 9) and gives the person back as the list shows them."""
    async with database_of(request).org_session(auth.payload.org_id) as session:
        user = await set_roles(session, user_id, body.roles, by=auth.user.id)
    return person_out(user, settings_of(request).org, now())
