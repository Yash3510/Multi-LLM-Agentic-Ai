import uuid

import httpx
import jwt
import pytest
from sqlalchemy import update

from fource.common import Settings
from fource.db import Database
from fource.identity import User

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
GRACE = {"email": "grace@example.com", "password": PASSWORD, "name": "Grace"}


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
