import sqlite3
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

import httpx
import jwt
import pytest
from pydantic import SecretStr
from sqlalchemy import update

from fource.common import Settings
from fource.db import Database
from fource.identity import User, issue_token, setup_code
from fource.server.main import create_app
from fource.server.migrate import upgrade

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
GRACE = {"email": "grace@example.com", "password": PASSWORD, "name": "Grace"}


@asynccontextmanager
async def client_of(settings: Settings) -> AsyncGenerator[tuple[httpx.AsyncClient, Database]]:
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, app.state.database
    await app.state.database.dispose()


def answer(response: httpx.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


async def test_a_raised_version_refuses_the_cookie_and_the_bearer_token_alike(
    client: httpx.AsyncClient, settings: Settings
) -> None:
    signed_up = await client.post("/api/auth/signup", json=GRACE)
    bearer = {"Authorization": f"Bearer {signed_up.json()['token']}"}
    csrf = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    database = Database(settings.database_url.get_secret_value())
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        raised = update(User).where(User.email == GRACE["email"]).values(token_version=1)
        await session.execute(raised)
    await database.dispose()
    by_cookie = [
        await client.get("/api/auth/session"),
        await client.post("/api/auth/signout", headers=csrf),
    ]
    client.cookies.clear()
    by_bearer = await client.get("/api/auth/session", headers=bearer)
    for response in [*by_cookie, by_bearer]:
        assert answer(response) == (401, "not_authenticated")
        assert response.json()["error"]["message"] == "Sign in again."


async def test_a_token_from_before_tokens_had_a_version_is_refused(
    client: httpx.AsyncClient, settings: Settings
) -> None:
    user = (await client.post("/api/auth/signup", json=GRACE)).json()["user"]
    database = Database(settings.database_url.get_secret_value())
    org_id = await database.org_id(settings.org)
    await database.dispose()
    old = {"sub": user["id"], "org": str(org_id), "jti": str(uuid.uuid4()), "exp": 2**31, "iat": 0}
    token = jwt.encode(old, settings.secret_key.get_secret_value(), algorithm="HS256")
    client.cookies.clear()
    client.cookies.set("fource_token", token)
    by_cookie = await client.get("/api/auth/session")
    client.cookies.clear()
    by_bearer = await client.get("/api/auth/session", headers={"Authorization": f"Bearer {token}"})
    assert answer(by_cookie) == answer(by_bearer) == (401, "not_authenticated")


@pytest.fixture
def at_0009(tmp_path: Path) -> Path:
    """An install that pulled the token version without migrating. Sync, as migrations run their
    own event loop."""
    path = tmp_path / "at-0009.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}", "0009")
    return path


def on(settings: Settings, path: Path) -> Settings:
    url = SecretStr(f"sqlite+aiosqlite:///{path.as_posix()}")
    return settings.model_copy(update={"database_url": url})


async def test_setting_up_a_database_at_0009_says_setup_incomplete(
    at_0009: Path, settings: Settings
) -> None:
    async with client_of(on(settings, at_0009)) as (client, database):
        org_id = await database.org_id(settings.org)
        assert org_id is not None
        code = setup_code(settings.secret_key.get_secret_value(), org_id)
        set_up = await client.post("/api/setup", json={**GRACE, "code": code})
    assert answer(set_up) == (503, "setup_incomplete")


async def test_every_call_that_reads_a_user_says_setup_incomplete_at_0009(
    at_0009: Path, settings: Settings
) -> None:
    connection = sqlite3.connect(at_0009)
    connection.execute(  # someone from before the upgrade, so setup is closed
        "INSERT INTO users (id, org_id, created_at, email, display_name, password_hash, roles,"
        " is_active, failed_signins)"
        " SELECT ?, id, '2026-12-25 10:22:31', 'ada@example.com', '', 'x', '[\"Admin\"]', 1, 0"
        " FROM orgs",
        (uuid.uuid4().hex,),
    )
    connection.commit()
    connection.close()
    async with client_of(on(settings, at_0009)) as (client, database):
        org_id = await database.org_id(settings.org)
        assert org_id is not None
        secret = settings.secret_key.get_secret_value()
        ttl = timedelta(hours=1)
        token = issue_token(user_id=uuid.uuid4(), org_id=org_id, version=0, secret=secret, ttl=ttl)
        bearer = {"Authorization": f"Bearer {token.token}"}
        answers = [
            await client.post("/api/auth/signin", json=GRACE),
            await client.post("/api/auth/signup", json=GRACE),
            await client.get("/api/auth/session", headers=bearer),
            await client.post("/api/auth/signout", headers=bearer),
            await client.get("/api/admin/users", headers=bearer),
        ]
    for response in answers:
        assert answer(response) == (503, "setup_incomplete")
