from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from fource.common import Settings
from fource.db import Database
from fource.identity import client_address_digest, setup_code
from fource.ledger import Entry, EntryType, read_entries
from fource.live import LiveUnavailable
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


async def entries_of(app: FastAPI, settings: Settings) -> list[Entry]:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def entry_types(app: FastAPI, settings: Settings) -> list[str]:
    return [entry.type for entry in await entries_of(app, settings)]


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
    assert response.json()["user"]["display_name"] == "Ada"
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
    entries = await entries_of(app, settings)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (403, "setup_code_wrong")
    assert still.json()["first_account"] is True
    assert [entry.type for entry in entries] == [EntryType.SETUP_REFUSED]
    assert entries[0].inputs_sha256 == client_address_digest("10.0.0.7", SECRET)


@pytest.mark.parametrize(
    ("body", "code"),
    [({"password": "short"}, "weak_password"), ({"email": "ada"}, "invalid_email")],
)
async def test_a_weak_password_or_an_invalid_email_leaves_setup_open(
    settings: Settings, body: dict[str, str], code: str
) -> None:
    app = create_app(settings)
    async with client_of(app) as client:
        response = await set_up_as(client, await code_of(app, settings), **body)
        still = await client.get("/api/setup")
    types = await entry_types(app, settings)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (422, code)
    assert still.json()["first_account"] is True
    assert types == []  # nothing was recorded


async def test_setup_once_an_account_exists_is_setup_done(client: httpx.AsyncClient) -> None:
    response = await set_up_as(client, WRONG, email="grace@example.com")
    assert (response.status_code, response.json()["error"]["code"]) == (409, "setup_done")


async def test_setup_shares_the_budget_of_sign_in_and_sign_up(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"signin_attempts_per_minute": 2}))
    async with client_of(app) as client:
        tried = [(await set_up_as(client, WRONG)).status_code for _ in range(2)]
        right = await set_up_as(client, await code_of(app, settings))  # even the right code
        signup = await client.post(
            "/api/auth/signup", json={"email": "grace@example.com", "password": PASSWORD}
        )
    await app.state.database.dispose()
    assert tried == [403, 403]
    assert (right.status_code, right.json()["error"]["code"]) == (429, "rate_limited")
    too_many = "Too many attempts from this address. Try again in a minute."
    assert right.json()["error"]["message"] == too_many  # sign-up's words, which setup shares
    assert (signup.status_code, signup.json()["error"]["code"]) == (429, "rate_limited")


async def test_setup_and_sign_up_on_an_unmigrated_database_say_so(
    tmp_path: Path, settings: Settings
) -> None:
    bare = f"sqlite+aiosqlite:///{(tmp_path / 'bare.db').as_posix()}"
    app = create_app(settings.model_copy(update={"database_url": SecretStr(bare)}))
    signup = {"email": "grace@example.com", "password": PASSWORD}
    async with client_of(app) as client:
        answers = [await client.get("/api/setup"), await set_up_as(client, WRONG)]
        answers.append(await client.post("/api/auth/signup", json=signup))
    await app.state.database.dispose()
    for response in answers:
        assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


async def test_setup_for_an_organisation_with_no_row_says_the_database_is_not_set_up(
    settings: Settings,
) -> None:
    app = create_app(settings.model_copy(update={"org": "nowhere"}))
    async with client_of(app) as client:
        answers = [await client.get("/api/setup"), await set_up_as(client, WRONG)]
    await app.state.database.dispose()
    for response in answers:
        assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


async def test_setup_is_paused_when_the_limit_cannot_be_checked(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(settings)

    async def unreachable(*args: object, **kwargs: object) -> None:
        raise LiveUnavailable("The live store (Redis) can't be reached.")

    monkeypatch.setattr(app.state.live.limits, "hit", unreachable)
    async with client_of(app) as client:
        response = await set_up_as(client, await code_of(app, settings))
    types = await entry_types(app, settings)
    await app.state.database.dispose()
    code = response.json()["error"]["code"]
    assert (response.status_code, code) == (503, "rate_limit_unavailable")
    paused = "Setup is paused: the server can't check its rate limit. Try again in a minute."
    assert response.json()["error"]["message"] == paused  # setup's own words
    assert types == []  # nothing was written
