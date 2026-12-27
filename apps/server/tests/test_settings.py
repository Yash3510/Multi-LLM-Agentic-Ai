import sqlite3
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import Settings
from fource.db import Database
from fource.identity import Role, create_user
from fource.ledger import Entry, read_entries
from fource.server.main import create_app
from fource.server.migrate import upgrade

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
SETTINGS = "/api/admin/settings"


@asynccontextmanager
async def org_session(app: FastAPI, settings: Settings) -> AsyncGenerator[AsyncSession]:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        yield session


async def app_with(settings: Settings) -> FastAPI:
    """Zoe, an Admin, and Ada, a Viewer."""
    app = create_app(settings)
    async with org_session(app, settings) as session:
        for name, held in {"zoe": [Role.ADMIN], "ada": [Role.VIEWER]}.items():
            await create_user(session, email=f"{name}@example.com", password=PASSWORD, roles=held)
    return app


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    """The in-process transport sends no lifespan events, so the engine is closed here."""
    app = await app_with(settings)
    yield app
    await app.state.database.dispose()


@asynccontextmanager
async def client_of(app: FastAPI) -> AsyncGenerator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def sign_in(client: httpx.AsyncClient, name: str) -> str:
    """Signs in as name@example.com and gives back the account's id."""
    body = {"email": f"{name}@example.com", "password": PASSWORD}
    response = await client.post("/api/auth/signin", json=body)
    assert response.status_code == 200
    return response.json()["user"]["id"]


async def switch(client: httpx.AsyncClient, body: object) -> httpx.Response:
    headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    return await client.patch(SETTINGS, json=body, headers=headers)


async def sign_up(client: httpx.AsyncClient) -> httpx.Response:
    body = {"email": "grace@example.com", "password": PASSWORD, "name": "Grace"}
    return await client.post("/api/auth/signup", json=body)


async def entries(app: FastAPI, settings: Settings) -> list[Entry]:
    async with org_session(app, settings) as session:
        return [entry async for entry in read_entries(session)]


async def test_an_admin_reads_the_switch_and_the_servers_setting(
    app: FastAPI, settings: Settings
) -> None:
    async with client_of(app) as client:
        await sign_in(client, "zoe")
        before = len(await entries(app, settings))
        response = await client.get(SETTINGS)
    expected = {"signup": "approval", "server_signup": "approval"}
    assert (response.status_code, response.json()) == (200, expected)
    assert len(await entries(app, settings)) == before  # reading writes nothing


async def test_an_admin_turns_sign_up_off_and_no_one_can_sign_up(
    app: FastAPI, settings: Settings
) -> None:
    async with client_of(app) as client:
        zoe = await sign_in(client, "zoe")
        response = await switch(client, {"signup": "off"})
        read = await client.get(SETTINGS)
    expected = {"signup": "off", "server_signup": "approval"}
    assert (response.status_code, response.json(), read.json()) == (200, expected, expected)
    last = (await entries(app, settings))[-1]
    assert (last.type, last.actor) == ("config.change", f"user:{zoe}")
    assert last.refs == {"field": "signup", "value": "off"}
    async with client_of(app) as visitor:
        state = (await visitor.get("/api/setup")).json()
        refused = await sign_up(visitor)
    assert state == {"first_account": False, "sign_up": False}
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "signup_closed")


async def test_turning_sign_up_back_on_offers_it_again(app: FastAPI, settings: Settings) -> None:
    async with client_of(app) as client:
        await sign_in(client, "zoe")
        for value in ("off", "approval"):
            assert (await switch(client, {"signup": value})).json()["signup"] == value
    async with client_of(app) as visitor:
        assert (await visitor.get("/api/setup")).json()["sign_up"] is True
        assert (await sign_up(visitor)).status_code == 200
    changes = [e.refs["value"] for e in await entries(app, settings) if e.type == "config.change"]
    assert changes == ["off", "approval"]


async def test_the_servers_off_wins_whatever_the_switch_says(settings: Settings) -> None:
    app = await app_with(settings.model_copy(update={"signup": "off"}))
    try:
        async with client_of(app) as client:
            await sign_in(client, "zoe")
            read = await client.get(SETTINGS)
            state = (await client.get("/api/setup")).json()
    finally:
        await app.state.database.dispose()
    assert read.json() == {"signup": "approval", "server_signup": "off"}
    assert state["sign_up"] is False


async def test_without_the_admin_role_the_switch_is_neither_shown_nor_changed(
    app: FastAPI, settings: Settings
) -> None:
    async with client_of(app) as client:
        await sign_in(client, "ada")
        before = len(await entries(app, settings))
        read = await client.get(SETTINGS)
        changed = await switch(client, {"signup": "off"})
    for response in (read, changed):
        assert (response.status_code, response.json()["error"]["role"]) == (403, "Admin")
    assert len(await entries(app, settings)) == before
    async with client_of(app) as visitor:
        assert (await visitor.get("/api/setup")).json()["sign_up"] is True


@pytest.mark.parametrize("body", [{"signup": "maybe"}, {"signup": None}, {}])
async def test_a_value_the_switch_does_not_take_is_refused(
    app: FastAPI, settings: Settings, body: object
) -> None:
    async with client_of(app) as client:
        await sign_in(client, "zoe")
        before = len(await entries(app, settings))
        response = await switch(client, body)
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_failed")
    assert len(await entries(app, settings)) == before


async def test_changing_the_switch_needs_the_csrf_header(app: FastAPI) -> None:
    async with client_of(app) as client:
        await sign_in(client, "zoe")
        response = await client.patch(SETTINGS, json={"signup": "off"})
    assert (response.status_code, response.json()["error"]["code"]) == (403, "csrf_failed")


async def test_the_contract_declares_the_switchs_refusals(app: FastAPI) -> None:
    paths = app.openapi()["paths"][SETTINGS]
    for method, statuses in {
        "get": ("401", "403", "503"),
        "patch": ("401", "403", "422", "503"),
    }.items():
        for status in statuses:
            schema = paths[method]["responses"][status]["content"]["application/json"]["schema"]
            assert schema["$ref"] == "#/components/schemas/ErrorOut"


@pytest.fixture
def no_settings_table(tmp_path: Path) -> str:
    """A database without the settings table but with today's users. An install behind 0009 also
    lacks the users column 0010 adds, so its signed-in calls stop at the guard; dropping the
    table alone reaches the routes' own check. Sync, as migrations run their own event loop."""
    path = tmp_path / "no-settings.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE org_settings")
    connection.close()
    return url


async def test_before_migration_0009_the_switch_setup_and_sign_up_say_so(
    no_settings_table: str, settings: Settings
) -> None:
    """The guard reads only users, so an Admin's token gets through to a table that isn't
    there: every call that reads the switch says so."""
    app = await app_with(settings.model_copy(update={"database_url": SecretStr(no_settings_table)}))
    try:
        async with client_of(app) as client:
            await sign_in(client, "zoe")
            answers = [await client.get(SETTINGS), await switch(client, {"signup": "off"})]
        async with client_of(app) as visitor:
            answers += [await visitor.get("/api/setup"), await sign_up(visitor)]
    finally:
        await app.state.database.dispose()
    for response in answers:
        assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")
