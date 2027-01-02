from collections.abc import Callable
from datetime import timedelta
from typing import Annotated, Any

import httpx
import pytest
from fastapi import APIRouter, Depends, FastAPI, WebSocket
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, iter_route_contexts
from sqlalchemy import update

from fource.common import Settings
from fource.db import Database
from fource.identity import Role, User, create_user, issue_token
from fource.ledger import read_entries
from fource.server.deps import (
    Approved,
    Auth,
    SignedIn,
    approved,
    requires,
    requires_any,
    signed_in,
)
from fource.server.main import create_app

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
FOR_ADMINS = "/api/test/admins"
FOR_APPROVED = "/api/test/approved"
FOR_EITHER = "/api/test/either"


def guarded(settings: Settings) -> FastAPI:
    """The app with three routes of its own: one for any approved account, one for Admins,
    one for Admins and Pack Approvers."""
    app = create_app(settings)

    async def for_admins(auth: Annotated[Auth, Depends(requires(Role.ADMIN))]) -> str:
        return auth.user.email

    async def for_approved(auth: Approved) -> str:
        return auth.user.email

    async def for_either(
        auth: Annotated[Auth, Depends(requires_any(Role.ADMIN, Role.PACK_APPROVER))],
    ) -> str:
        return auth.user.email

    app.add_api_route(FOR_ADMINS, for_admins)
    app.add_api_route(FOR_EITHER, for_either)
    app.add_api_route(FOR_APPROVED, for_approved)
    return app


def client_of(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def bearer(app: FastAPI, settings: Settings, email: str, roles: list[Role]) -> dict[str, str]:
    """A person with these roles, and the header that signs them in."""
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        user = await create_user(session, email=email, password=PASSWORD, roles=roles)
    secret = settings.secret_key.get_secret_value()
    token = issue_token(
        user_id=user.id, org_id=org_id, version=0, secret=secret, ttl=timedelta(hours=1)
    )
    return {"Authorization": f"Bearer {token.token}"}


async def give_roles(app: FastAPI, settings: Settings, email: str, roles: list[Role]) -> None:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        await session.execute(update(User).where(User.email == email).values(roles=roles))


async def entry_count(app: FastAPI, settings: Settings) -> int:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        return len([entry async for entry in read_entries(session)])


async def test_signed_out_the_guarded_routes_answer_not_authenticated(settings: Settings) -> None:
    app = guarded(settings)
    async with client_of(app) as client:
        answers = [await client.get(path) for path in (FOR_APPROVED, FOR_ADMINS)]
    await app.state.database.dispose()
    for response in answers:
        assert (response.status_code, response.json()["error"]["code"]) == (
            401,
            "not_authenticated",
        )


async def test_a_waiting_account_gets_approval_pending_and_nothing_is_recorded(
    settings: Settings,
) -> None:
    app = guarded(settings)
    waiting = await bearer(app, settings, "wendy@example.com", [])
    before = await entry_count(app, settings)
    async with client_of(app) as client:
        answers = [await client.get(path, headers=waiting) for path in (FOR_APPROVED, FOR_ADMINS)]
        session = await client.get("/api/auth/session", headers=waiting)
    after = await entry_count(app, settings)
    await app.state.database.dispose()
    for response in answers:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "approval_pending"
        assert "role" not in response.json()["error"]  # only forbidden names a role
    assert session.status_code == 200  # it still reads its own session
    assert after == before  # a refusal writes no entry


async def test_a_waiting_account_signs_out_and_its_token_stops_working(settings: Settings) -> None:
    app = create_app(settings)
    waiting = await bearer(app, settings, "wendy@example.com", [])
    async with client_of(app) as client:
        signed_out = await client.post("/api/auth/signout", headers=waiting)
        session = await client.get("/api/auth/session", headers=waiting)
    await app.state.database.dispose()
    assert signed_out.status_code == 204  # sign-out needs no approval
    assert (session.status_code, session.json()["error"]["code"]) == (401, "not_authenticated")


async def test_without_the_role_the_answer_is_forbidden_and_names_it(settings: Settings) -> None:
    app = guarded(settings)
    author = await bearer(app, settings, "alan@example.com", [Role.AUTHOR])
    async with client_of(app) as client:
        refused = await client.get(FOR_ADMINS, headers=author)
        allowed = await client.get(FOR_APPROVED, headers=author)
    await app.state.database.dispose()
    expected = {"code": "forbidden", "message": "This needs the Admin role.", "role": "Admin"}
    assert (refused.status_code, refused.json()) == (403, {"error": expected})
    assert (allowed.status_code, allowed.json()) == (200, "alan@example.com")


async def test_a_route_for_several_roles_lets_each_in_and_names_them_to_others(
    settings: Settings,
) -> None:
    app = guarded(settings)
    admin = await bearer(app, settings, "ada@example.com", [Role.ADMIN])
    approver = await bearer(app, settings, "pia@example.com", [Role.PACK_APPROVER])
    viewer = await bearer(app, settings, "vic@example.com", [Role.VIEWER])
    async with client_of(app) as client:
        answers = [await client.get(FOR_EITHER, headers=who) for who in (admin, approver)]
        refused = await client.get(FOR_EITHER, headers=viewer)
    await app.state.database.dispose()
    assert [(answer.status_code, answer.json()) for answer in answers] == [
        (200, "ada@example.com"),
        (200, "pia@example.com"),
    ]
    expected = {
        "code": "forbidden",
        "message": "This needs the Admin or Pack Approver role.",
        "role": "Admin, Pack Approver",
    }
    assert (refused.status_code, refused.json()) == (403, {"error": expected})


async def test_a_role_taken_away_applies_to_the_next_request(settings: Settings) -> None:
    app = guarded(settings)
    admin = await bearer(app, settings, "ada@example.com", [Role.ADMIN])
    async with client_of(app) as client:
        first = await client.get(FOR_ADMINS, headers=admin)
        await give_roles(app, settings, "ada@example.com", [Role.VIEWER])
        second = await client.get(FOR_ADMINS, headers=admin)
        await give_roles(app, settings, "ada@example.com", [])
        third = await client.get(FOR_APPROVED, headers=admin)
    await app.state.database.dispose()
    assert (first.status_code, first.json()) == (200, "ada@example.com")
    assert (second.status_code, second.json()["error"]["code"]) == (403, "forbidden")
    assert (third.status_code, third.json()["error"]["code"]) == (403, "approval_pending")


# What may skip the check (ADR-0048, point 6): the calls that need no sign-in, and the two a
# waiting account keeps, which still need one. Every other route needs an approved account.
PUBLIC = {
    ("GET", "/api/health"),
    ("POST", "/api/auth/signin"),
    ("POST", "/api/auth/signup"),
    ("GET", "/api/setup"),
    ("POST", "/api/setup"),
}
FOR_WAITING_ACCOUNTS = {("GET", "/api/auth/session"), ("POST", "/api/auth/signout")}


def runs(dependant: Dependant) -> set[Callable[..., Any]]:
    """Every dependency a route runs, however deep."""
    found: set[Callable[..., Any]] = set()
    for dependency in dependant.dependencies:
        if dependency.call is not None:
            found.add(dependency.call)
        found |= runs(dependency)
    return found


def unguarded(app: FastAPI) -> list[tuple[str, str]]:
    """The app's routes without the check they need: an approved account, or for the two a
    waiting account keeps, a signed-in one and no more. Included routers are read as FastAPI
    serves them; a route the walk can't read, such as a WebSocket or a mounted app, is listed by
    its kind, to be checked by hand."""
    documents = {app.openapi_url, app.docs_url, app.redoc_url, app.swagger_ui_oauth2_redirect_url}
    skipped: list[tuple[str, str]] = []
    for route in iter_route_contexts(app.routes):
        path = str(route.path)
        if not isinstance(route.original_route, APIRoute):
            if path not in documents:  # FastAPI's own, such as the OpenAPI document, are fine
                skipped.append((type(route.original_route).__name__, path))
            continue
        calls = runs(route.dependant)
        methods = route.methods
        assert methods is not None  # FastAPI gives every route its methods
        for method in sorted(methods):
            key = (method, path)
            if key in PUBLIC:
                continue
            if key in FOR_WAITING_ACCOUNTS:
                wrong = signed_in not in calls or approved in calls
            else:
                wrong = approved not in calls
            if wrong:
                skipped.append(key)
    return skipped


async def test_every_route_needs_an_approved_account_unless_it_is_listed(
    settings: Settings,
) -> None:
    app = create_app(settings)
    assert unguarded(app) == []
    assert unguarded(guarded(settings)) == []  # both role guards go through the check


async def test_a_route_that_skips_the_check_is_caught(settings: Settings) -> None:
    app = guarded(settings)

    async def signed_in_only(auth: SignedIn) -> str:
        return auth.user.email

    async def open_to_all() -> str:
        return "anyone"

    app.add_api_route("/api/test/signed-in", signed_in_only)
    app.add_api_route("/api/test/open", open_to_all)
    assert unguarded(app) == [("GET", "/api/test/signed-in"), ("GET", "/api/test/open")]


async def test_the_two_routes_of_a_waiting_account_behind_the_check_are_caught(
    settings: Settings,
) -> None:
    app = create_app(settings)

    async def approved_only(auth: Approved) -> str:
        return auth.user.email

    app.add_api_route("/api/auth/session", approved_only)
    app.add_api_route("/api/auth/signout", approved_only, methods=["POST"])
    assert unguarded(app) == [("GET", "/api/auth/session"), ("POST", "/api/auth/signout")]


async def test_a_route_of_an_included_router_that_skips_the_check_is_caught(
    settings: Settings,
) -> None:
    app = create_app(settings)
    router = APIRouter(prefix="/api/test")

    async def open_to_all() -> str:
        return "anyone"

    router.add_api_route("/open", open_to_all)
    app.include_router(router)
    assert unguarded(app) == [("GET", "/api/test/open")]


async def test_a_route_the_walk_cannot_read_is_listed(settings: Settings) -> None:
    app = create_app(settings)

    async def events(websocket: WebSocket) -> None:
        await websocket.close()

    app.add_api_websocket_route("/api/test/events", events)
    assert unguarded(app) == [("APIWebSocketRoute", "/api/test/events")]
