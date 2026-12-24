from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import Settings, now
from fource.db import Database, Org
from fource.identity import Role, User, create_user
from fource.ledger import read_entries
from fource.server.main import create_app

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
PEOPLE = "/api/admin/users"


@asynccontextmanager
async def org_session(app: FastAPI, settings: Settings) -> AsyncGenerator[AsyncSession]:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        yield session


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    """Zoe, an Admin whose email sorts last; Ada, a Viewer and Skill Approver; Bo, with no
    role. The in-process transport sends no lifespan events, so the engine is closed here."""
    app = create_app(settings)
    roles = {"zoe": [Role.ADMIN], "ada": [Role.VIEWER, Role.SKILL_APPROVER], "bo": []}
    async with org_session(app, settings) as session:
        for name, held in roles.items():
            email = f"{name}@example.com"
            await create_user(session, email=email, password=PASSWORD, roles=held)
    yield app
    await app.state.database.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def sign_in(client: httpx.AsyncClient, name: str) -> None:
    body = {"email": f"{name}@example.com", "password": PASSWORD}
    assert (await client.post("/api/auth/signin", json=body)).status_code == 200


async def entry_count(app: FastAPI, settings: Settings) -> int:
    async with org_session(app, settings) as session:
        return len([entry async for entry in read_entries(session)])


async def test_without_the_admin_role_the_refusal_names_it(client: httpx.AsyncClient) -> None:
    await sign_in(client, "ada")
    response = await client.get(PEOPLE)
    assert response.status_code == 403
    expected = {"code": "forbidden", "message": "This needs the Admin role.", "role": "Admin"}
    assert response.json() == {"error": expected}


async def test_reading_the_people_writes_no_entry(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "zoe")
    before = await entry_count(app, settings)
    assert (await client.get(PEOPLE)).status_code == 200
    assert await entry_count(app, settings) == before


async def test_the_contract_declares_the_refusals_in_the_error_envelope(app: FastAPI) -> None:
    responses = app.openapi()["paths"][PEOPLE]["get"]["responses"]
    for status in ("401", "403", "503"):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema["$ref"] == "#/components/schemas/ErrorOut"


async def person(session: AsyncSession, email: str) -> User:
    user = await session.scalar(select(User).where(User.email == email))
    assert user is not None
    return user


async def test_an_admin_sees_everyone_themselves_first_then_by_email(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    async with org_session(app, settings) as session:
        (await person(session, "bo@example.com")).is_active = False  # deactivated, still shown
    await sign_in(client, "zoe")
    response = await client.get(PEOPLE)
    assert response.status_code == 200
    zoe, ada, bo = response.json()
    assert [zoe["email"], ada["email"], bo["email"]] == [
        "zoe@example.com",
        "ada@example.com",
        "bo@example.com",
    ]
    assert zoe["roles"] == ["Admin"] and bo["roles"] == []
    assert ada["roles"] == ["Viewer", "Skill Approver"]
    assert zoe["last_signin_at"] is not None and ada["last_signin_at"] is None
    assert [row["is_active"] for row in (zoe, ada, bo)] == [True, True, False]
    assert all(row["locked_until"] is None for row in (zoe, ada, bo))
    assert {row["org"] for row in (zoe, ada, bo)} == {settings.org}
    assert set(zoe) == {
        *("id", "email", "display_name", "roles", "org"),
        *("is_active", "locked_until", "last_signin_at", "created_at"),
    }


async def test_a_lockout_shows_only_while_it_lasts(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    until = (now() + timedelta(minutes=10)).replace(microsecond=0)
    async with org_session(app, settings) as session:
        (await person(session, "ada@example.com")).locked_until = until
        (await person(session, "bo@example.com")).locked_until = now() - timedelta(minutes=1)
    await sign_in(client, "zoe")
    rows = {row["email"]: row for row in (await client.get(PEOPLE)).json()}
    assert datetime.fromisoformat(rows["ada@example.com"]["locked_until"]) == until
    assert rows["bo@example.com"]["locked_until"] is None  # run out, though still stored


async def test_another_organisations_people_are_never_shown(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    database: Database = app.state.database
    async with database.session() as session:
        other = Org(slug="other", name="Other")
        session.add(other)
        await session.commit()
    async with database.org_session(other.id) as session:
        await create_user(session, email="eve@example.com", password=PASSWORD, roles=[Role.ADMIN])
    await sign_in(client, "zoe")
    emails = [row["email"] for row in (await client.get(PEOPLE)).json()]
    assert emails == ["zoe@example.com", "ada@example.com", "bo@example.com"]
