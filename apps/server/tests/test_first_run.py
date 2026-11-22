import httpx
import pytest
from fastapi import FastAPI

from fource.common import Settings
from fource.db import Database
from fource.identity import setup_code
from fource.ledger import EntryType, read_entries
from fource.server.main import create_app

pytestmark = pytest.mark.anyio
SECRET = "s" * 40  # the settings fixture's
PASSWORD = "correct horse battery"
WRONG = "0000-0000-0000-0000"


def client_of(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app, client=("10.0.0.7", 1234))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def code_of(app: FastAPI, settings: Settings) -> str:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    return setup_code(SECRET, org_id)


async def entry_types(app: FastAPI, settings: Settings) -> list[str]:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        return [entry.type async for entry in read_entries(session)]


async def set_up_as(client: httpx.AsyncClient, code: str, **body: str) -> httpx.Response:
    sent = {"code": code, "email": "ada@example.com", "password": PASSWORD, "name": "Ada"}
    return await client.post("/api/setup", json=sent | body)


@pytest.mark.parametrize(("signup", "offered"), [("approval", True), ("off", False)])
async def test_a_fresh_server_makes_its_first_admin_from_the_setup_code(
    settings: Settings, signup: str, offered: bool
) -> None:
    app = create_app(settings.model_copy(update={"signup": signup}))
    async with client_of(app) as client:
        before = await client.get("/api/setup")
        response = await set_up_as(client, await code_of(app, settings))
        session = await client.get("/api/auth/session")
        after = await client.get("/api/setup")
    types = await entry_types(app, settings)
    await app.state.database.dispose()
    assert (before.status_code, before.json()) == (200, {"first_account": True, "sign_up": False})
    assert (response.status_code, response.json()["user"]["roles"]) == (200, ["Admin"])
    cookies = response.headers.get_list("set-cookie")
    assert [cookie.split("=")[0] for cookie in cookies] == ["fource_token", "fource_csrf"]
    assert (session.status_code, session.json()["email"]) == (200, "ada@example.com")
    assert after.json() == {"first_account": False, "sign_up": offered}
    assert types == [EntryType.USER_CREATE, EntryType.SIGNIN_SUCCESS]


async def test_a_wrong_setup_code_is_refused_and_recorded(settings: Settings) -> None:
    app = create_app(settings)
    async with client_of(app) as client:
        response = await set_up_as(client, WRONG)
        still = await client.get("/api/setup")
    types = await entry_types(app, settings)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (403, "setup_code_wrong")
    assert still.json()["first_account"] is True
    assert types == [EntryType.SETUP_REFUSED]


async def test_setup_once_an_account_exists_is_setup_done(client: httpx.AsyncClient) -> None:
    response = await set_up_as(client, WRONG, email="grace@example.com")
    assert (response.status_code, response.json()["error"]["code"]) == (409, "setup_done")
