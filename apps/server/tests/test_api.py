import json
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError, ProgrammingError
from starlette.exceptions import HTTPException as StarletteHTTPException

from fource.common import FourceError, Settings
from fource.db import CrossOrgWrite, Database
from fource.identity import (
    AccountLocked,
    EmailTaken,
    Forbidden,
    InvalidCredentials,
    InvalidDisplayName,
    InvalidEmail,
    NotAuthenticated,
    Role,
    WeakPassword,
    client_address_digest,
    create_user,
    issue_token,
)
from fource.knowledge import Scan, Scanner
from fource.ledger import EntryType, read_entries
from fource.live import Hit, Live, LiveUnavailable, MemoryLive, RateLimiter
from fource.models import open_gateway
from fource.server.errors import CsrfFailed, SetupIncomplete
from fource.server.main import app_factory, create_app
from fource.server.migrate import upgrade
from fource.storage import LocalBlobs, Storage

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"


async def sign_in(client: httpx.AsyncClient, password: str = PASSWORD) -> httpx.Response:
    return await client.post(
        "/api/auth/signin", json={"email": "ada@example.com", "password": password}
    )


async def get_from(app: FastAPI, path: str, *, raise_exceptions: bool = True) -> httpx.Response:
    """One request to an app of its own; the engine is closed afterwards."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=raise_exceptions)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path)
    finally:
        await app.state.database.dispose()


async def test_health_reports_the_database(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/health")
    # No FOURCE_REDIS_URL; local files under FOURCE_DATA_DIR.
    expected = {"status": "ok", "database": "ok", "redis": "off", "storage": "ok", "models": "off"}
    expected["scanner"] = "off"  # the fixture's settings name none
    assert (response.status_code, response.json()) == (200, expected)


async def test_health_reports_an_unreachable_database(settings: Settings) -> None:
    unreachable = SecretStr("postgresql+psycopg://nobody:wrong@127.0.0.1:1/none")
    app = create_app(settings.model_copy(update={"database_url": unreachable}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    await app.state.database.dispose()
    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "database": "unavailable",
        "redis": "off",
        "storage": "ok",
        "models": "off",
        "scanner": "off",
    }


async def test_sign_in_sets_both_cookies_and_returns_a_token(client: httpx.AsyncClient) -> None:
    response = await sign_in(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "ada@example.com"
    assert body["user"]["roles"] == ["Admin"] and body["user"]["org"] == "default"
    assert body["token"] and body["expires_at"]
    cookies = response.headers.get_list("set-cookie")
    token_cookie = next(c for c in cookies if c.startswith("fource_token="))
    csrf_cookie = next(c for c in cookies if c.startswith("fource_csrf="))
    assert "HttpOnly" in token_cookie and "SameSite=strict" in token_cookie
    assert "HttpOnly" not in csrf_cookie and "SameSite=strict" in csrf_cookie


async def test_the_session_reads_the_cookie(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    response = await client.get("/api/auth/session")
    assert (response.status_code, response.json()["email"]) == (200, "ada@example.com")


async def test_the_session_reads_a_bearer_token(client: httpx.AsyncClient) -> None:
    token = (await sign_in(client)).json()["token"]
    client.cookies.clear()
    response = await client.get("/api/auth/session", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


async def test_signing_out_by_cookie_needs_the_csrf_header(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    refused = await client.post("/api/auth/signout")
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "csrf_failed")
    header = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    assert (await client.post("/api/auth/signout", headers=header)).status_code == 204


async def test_signing_out_by_bearer_needs_no_csrf_and_revokes(client: httpx.AsyncClient) -> None:
    token = (await sign_in(client)).json()["token"]
    client.cookies.clear()
    bearer = {"Authorization": f"Bearer {token}"}
    assert (await client.post("/api/auth/signout", headers=bearer)).status_code == 204
    after = await client.get("/api/auth/session", headers=bearer)
    assert (after.status_code, after.json()["error"]["code"]) == (401, "not_authenticated")


async def test_a_wrong_password_is_invalid_credentials(client: httpx.AsyncClient) -> None:
    response = await sign_in(client, "wrong horse battery")
    assert (response.status_code, response.json()["error"]["code"]) == (401, "invalid_credentials")


async def test_the_sixth_attempt_after_five_failures_is_locked(client: httpx.AsyncClient) -> None:
    for _ in range(5):
        await sign_in(client, "wrong horse battery")
    response = await sign_in(client)
    assert (response.status_code, response.json()["error"]["code"]) == (423, "account_locked")


async def test_no_token_is_not_authenticated(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/auth/session")
    assert (response.status_code, response.json()["error"]["code"]) == (401, "not_authenticated")


async def test_a_huge_password_is_refused_before_hashing(client: httpx.AsyncClient) -> None:
    response = await sign_in(client, "x" * 2_000_000)
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_failed")


async def test_the_contract_is_published_and_the_doc_pages_are_off(
    client: httpx.AsyncClient,
) -> None:
    contract = (await client.get("/api/openapi.json")).json()
    paths = ["/api/health", "/api/auth/signin", "/api/auth/signup", "/api/auth/session"]
    for path in [*paths, "/api/auth/signout"]:
        assert path in contract["paths"]
    assert (await client.get("/docs")).status_code == 404
    assert (await client.get("/redoc")).status_code == 404


KNOWN_ERRORS: list[tuple[type[FourceError], str, int]] = [
    (InvalidCredentials, "invalid_credentials", 401),
    (AccountLocked, "account_locked", 423),
    (NotAuthenticated, "not_authenticated", 401),
    (CsrfFailed, "csrf_failed", 403),
    (InvalidDisplayName, "validation_failed", 422),
    (WeakPassword, "weak_password", 422),
    (InvalidEmail, "invalid_email", 422),
    (EmailTaken, "email_taken", 409),
    (CrossOrgWrite, "cross_org_write", 403),
    (SetupIncomplete, "setup_incomplete", 503),
]


@pytest.mark.parametrize(("error", "code", "status"), KNOWN_ERRORS)
async def test_every_known_error_keeps_its_status_in_the_envelope(
    settings: Settings, error: type[FourceError], code: str, status: int
) -> None:
    app = create_app(settings)

    async def fail() -> None:
        raise error("Something to act on.")

    app.add_api_route("/api/fail", fail)
    response = await get_from(app, "/api/fail")
    assert response.status_code == status
    assert response.json() == {"error": {"code": code, "message": "Something to act on."}}


async def test_a_forbidden_answer_names_the_role_it_needs(settings: Settings) -> None:
    app = create_app(settings)

    async def fail() -> None:
        raise Forbidden("This needs the Admin role.", role=Role.ADMIN)

    app.add_api_route("/api/fail", fail)
    response = await get_from(app, "/api/fail")
    assert response.status_code == 403
    expected = {"code": "forbidden", "message": "This needs the Admin role.", "role": "Admin"}
    assert response.json() == {"error": expected}


async def test_an_unexpected_error_is_a_generic_500_with_no_detail(settings: Settings) -> None:
    app = create_app(settings)

    async def explode() -> None:
        raise RuntimeError("password=hunter2 at /srv/fource/secret.py")

    app.add_api_route("/api/explode", explode)
    response = await get_from(app, "/api/explode", raise_exceptions=False)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    for leaked in ("hunter2", "secret.py", "RuntimeError", "Traceback"):
        assert leaked not in response.text


@pytest.mark.parametrize(
    "content",
    [
        b'{"email": "ada@example.com", "password": ["hunter2hunter2"]}',
        b'{"email": ["ada@example.com"], "password": "hunter2hunter2"}',
        b'{"password": "hunter2hunter2"}',
        b'["hunter2hunter2"]',
        b'"hunter2hunter2"',
        b'{"email": "ada@example.com", "password": "hunter2hunter2"',
        b'{"email": "ada@example.com", "password": "' + b"hunter2" * 1000 + b'"}',
    ],
)
async def test_a_validation_error_never_echoes_what_was_sent(
    client: httpx.AsyncClient, content: bytes
) -> None:
    response = await client.post(
        "/api/auth/signin", content=content, headers={"Content-Type": "application/json"}
    )
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_failed")
    assert "hunter2" not in response.text


@pytest.mark.parametrize("content_type", ["application/x-www-form-urlencoded", "text/plain"])
async def test_a_body_that_is_not_json_is_a_validation_error(
    client: httpx.AsyncClient, content_type: str
) -> None:
    response = await client.post(
        "/api/auth/signin",
        content=b"email=ada@example.com&password=hunter2hunter2",
        headers={"Content-Type": content_type},
    )
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_failed")
    assert "hunter2" not in response.text


async def test_a_database_failure_while_signing_in_leaks_nothing(settings: Settings) -> None:
    unreachable = SecretStr("postgresql+psycopg://nobody:wrong@127.0.0.1:1/none")
    app = create_app(settings.model_copy(update={"database_url": unreachable}))
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await sign_in(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (500, "internal_error")
    for leaked in ("nobody", "127.0.0.1", "psycopg", "Traceback"):
        assert leaked not in response.text


async def sign_in_with_json_text(
    client: httpx.AsyncClient, email: str, password: str
) -> httpx.Response:
    """The two values are JSON string contents, so escapes like \\ud800 reach the server as sent
    (httpx's json= can't encode a lone surrogate)."""
    body = f'{{"email": "{email}", "password": "{password}"}}'
    return await client.post(
        "/api/auth/signin", content=body.encode(), headers={"Content-Type": "application/json"}
    )


@pytest.mark.parametrize(
    ("email", "password"),
    [("\\ud800@example.com", "correct horse battery"), ("ada@example.com", "correct\\ud800horse")],
)
async def test_a_lone_surrogate_is_refused_by_the_schema(
    client: httpx.AsyncClient, email: str, password: str
) -> None:
    response = await sign_in_with_json_text(client, email, password)
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_failed")


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("\\u0000@example.com", "correct horse battery"),
        ("ada@example.com\\u0000", "correct horse battery"),
        ("ada@example.com", "correct\\u0000horse battery"),
    ],
)
async def test_a_nul_in_the_email_or_password_is_just_a_wrong_password(
    client: httpx.AsyncClient, email: str, password: str
) -> None:
    response = await sign_in_with_json_text(client, email, password)
    assert (response.status_code, response.json()["error"]["code"]) == (401, "invalid_credentials")


async def test_a_mismatched_csrf_header_is_refused_and_the_token_survives(
    client: httpx.AsyncClient,
) -> None:
    await sign_in(client)
    refused = await client.post("/api/auth/signout", headers={"X-CSRF-Token": "not-the-cookie"})
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "csrf_failed")
    assert (await client.get("/api/auth/session")).status_code == 200


async def test_signing_out_with_no_csrf_cookie_is_refused(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    client.cookies.delete("fource_csrf")
    for header in ({"X-CSRF-Token": "anything"}, {"X-CSRF-Token": ""}, {}):
        refused = await client.post("/api/auth/signout", headers=header)
        assert (refused.status_code, refused.json()["error"]["code"]) == (403, "csrf_failed")
    assert (await client.get("/api/auth/session")).status_code == 200


async def test_a_non_ascii_csrf_header_is_refused_not_a_crash(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    refused = await client.post("/api/auth/signout", headers=[(b"x-csrf-token", b"caf\xe9")])
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "csrf_failed")


@pytest.mark.parametrize(
    "token",
    [b"", b"x", b"a.b.c", b"caf\xe9", b"\xff.\xfe.\xfd", b"x" * 100_000],
    ids=["empty", "one-char", "three-parts", "non-ascii", "invalid-utf8", "100k"],
)
async def test_a_garbage_bearer_token_is_not_authenticated(
    client: httpx.AsyncClient, token: bytes
) -> None:
    response = await client.get(
        "/api/auth/session", headers=[(b"authorization", b"Bearer " + token)]
    )
    assert (response.status_code, response.json()["error"]["code"]) == (401, "not_authenticated")


async def test_a_garbage_token_cookie_is_not_authenticated(client: httpx.AsyncClient) -> None:
    client.cookies.set("fource_token", "garbage")
    response = await client.get("/api/auth/session")
    assert (response.status_code, response.json()["error"]["code"]) == (401, "not_authenticated")


async def test_signing_out_clears_both_cookies(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    header = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    response = await client.post("/api/auth/signout", headers=header)
    cleared = response.headers.get_list("set-cookie")
    for name in ("fource_token", "fource_csrf"):
        assert any(c.startswith(f"{name}=") and "Max-Age=0" in c for c in cleared)


async def test_the_cookies_are_secure_only_over_https(client: httpx.AsyncClient) -> None:
    plain = (await sign_in(client)).headers.get_list("set-cookie")
    assert not any("Secure" in cookie for cookie in plain)
    client.base_url = httpx.URL("https://test")
    secure = (await sign_in(client)).headers.get_list("set-cookie")
    assert len(secure) == 2 and all("Secure" in cookie for cookie in secure)


async def test_the_factory_reads_its_settings_from_the_environment(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FOURCE_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("FOURCE_ORG", "elsewhere")
    app = app_factory()
    await app.state.database.dispose()
    assert app.state.settings.org == "elsewhere"
    assert app.state.settings.secret_key.get_secret_value() == "k" * 40


async def test_signing_in_before_the_database_is_set_up_says_so(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"org": "nowhere"}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await sign_in(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


def _schema_ref(contract: dict[str, Any], path: str, method: str, status: str) -> str:
    response = contract["paths"][path][method]["responses"][status]
    ref: str = response["content"]["application/json"]["schema"]["$ref"]
    return ref


async def test_the_contract_declares_the_error_envelope_not_fastapis_default(
    settings: Settings,
) -> None:
    app = create_app(settings)
    contract = app.openapi()
    await app.state.database.dispose()
    declared = {
        ("/api/auth/signin", "post"): ["401", "422", "423", "503"],
        ("/api/auth/signup", "post"): ["403", "409", "422", "429", "503"],
        ("/api/auth/session", "get"): ["401", "503"],
        ("/api/auth/signout", "post"): ["401", "403", "503"],
        ("/api/setup", "get"): ["503"],
        ("/api/setup", "post"): ["403", "409", "422", "429", "503"],
    }
    for (path, method), statuses in declared.items():
        for status in statuses:
            assert _schema_ref(contract, path, method, status) == "#/components/schemas/ErrorOut"
    assert "HTTPValidationError" not in json.dumps(contract)
    error = contract["components"]["schemas"]["ErrorOut"]["properties"]["error"]
    assert error["$ref"].endswith("/ErrorBody")
    body = contract["components"]["schemas"]["ErrorBody"]
    assert set(body["properties"]) == {"code", "message", "role"}  # role: only on forbidden
    assert body["required"] == ["code", "message"]
    assert body["properties"]["role"]["type"] == "string"  # absent when unused, never null


async def test_the_contract_declares_the_retry_after_header_of_the_429(
    settings: Settings,
) -> None:
    app = create_app(settings)
    contract = app.openapi()
    await app.state.database.dispose()
    refused = contract["paths"]["/api/auth/signin"]["post"]["responses"]["429"]
    assert _schema_ref(contract, "/api/auth/signin", "post", "429").endswith("/ErrorOut")
    header = refused["headers"]["Retry-After"]
    assert header["schema"] == {"type": "integer", "minimum": 1}
    assert "seconds" in header["description"].lower()


async def test_an_unknown_path_and_a_wrong_method_use_the_envelope(
    client: httpx.AsyncClient,
) -> None:
    missing = await client.get("/api/nope")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"
    wrong = await client.post("/api/health")
    assert wrong.status_code == 405
    assert wrong.json()["error"]["code"] == "method_not_allowed"
    assert wrong.headers["allow"]  # Starlette's own headers survive


async def test_another_starlette_error_gets_a_generic_code(settings: Settings) -> None:
    app = create_app(settings)

    async def teapot() -> None:
        raise StarletteHTTPException(status_code=418, detail="short and stout")

    app.add_api_route("/api/teapot", teapot)
    response = await get_from(app, "/api/teapot")
    assert response.status_code == 418
    assert response.json()["error"]["code"] == "http_error"


async def test_signing_in_to_an_unmigrated_database_says_so(
    tmp_path: Path, settings: Settings
) -> None:
    bare = f"sqlite+aiosqlite:///{(tmp_path / 'bare.db').as_posix()}"
    app = create_app(settings.model_copy(update={"database_url": SecretStr(bare)}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await sign_in(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


@pytest.fixture
def old(tmp_path: Path) -> str:
    """A slice 1 install after pulling slice 2: users exist, the ledger tables don't. Sync, as
    migrations run their own event loop."""
    url = f"sqlite+aiosqlite:///{(tmp_path / 'old.db').as_posix()}"
    upgrade(url, "0003")
    return url


async def test_signing_in_to_a_database_migrated_only_to_0003_says_so(
    old: str, settings: Settings
) -> None:
    app = create_app(settings.model_copy(update={"database_url": SecretStr(old)}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await sign_in(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


@pytest.fixture
def behind(tmp_path: Path) -> str:
    """An install that pulled the last sign-in time without migrating: users have no
    last_signin_at yet. Sync, as migrations run their own event loop."""
    url = f"sqlite+aiosqlite:///{(tmp_path / 'behind.db').as_posix()}"
    upgrade(url, "0007")
    return url


async def test_signing_in_to_a_database_migrated_only_to_0007_says_so(
    behind: str, settings: Settings
) -> None:
    app = create_app(settings.model_copy(update={"database_url": SecretStr(behind)}))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await sign_in(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


async def test_a_signed_in_call_before_migration_0008_meets_setup_incomplete_not_a_500(
    behind: str, settings: Settings
) -> None:
    """A token can outlive the database it was issued against, one restored from an older copy
    say, so the session and sign-out calls can read a user without last_signin_at."""
    app = create_app(settings.model_copy(update={"database_url": SecretStr(behind)}))
    org_id = await app.state.database.org_id(settings.org)
    assert org_id is not None
    secret = settings.secret_key.get_secret_value()
    token = issue_token(
        user_id=uuid.uuid4(), org_id=org_id, version=0, secret=secret, ttl=timedelta(hours=1)
    )
    headers = {"Authorization": f"Bearer {token.token}"}
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        answers = [
            await client.get("/api/auth/session", headers=headers),
            await client.post("/api/auth/signout", headers=headers),
        ]
    await app.state.database.dispose()
    for response in answers:
        assert (response.status_code, response.json()["error"]["code"]) == (
            503,
            "setup_incomplete",
        )


async def test_a_database_error_that_is_not_a_missing_table_stays_a_server_error(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*args: Any, **kwargs: Any) -> None:
        raise OperationalError("SELECT 1", None, Exception("connection refused"))

    monkeypatch.setattr("fource.server.routes.auth.sign_in", broken)
    with pytest.raises(OperationalError):
        await sign_in(client)


async def test_a_signed_in_call_meeting_another_database_error_stays_a_server_error(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(client)

    async def broken(*args: Any, **kwargs: Any) -> None:
        raise OperationalError("SELECT 1", None, Exception("connection refused"))

    monkeypatch.setattr("fource.server.deps.authenticate", broken)
    with pytest.raises(OperationalError):
        await client.get("/api/auth/session")


class DriverError(Exception):
    """What a driver's error carries: PostgreSQL's SQLSTATE."""

    def __init__(self, sqlstate: str) -> None:
        super().__init__("driver text")
        self.sqlstate = sqlstate


@pytest.mark.parametrize("sqlstate", ["42703", "42P01"])
async def test_postgresqls_missing_column_or_table_at_sign_in_says_setup_incomplete(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, sqlstate: str
) -> None:
    """PostgreSQL reports a missing column or table as a ProgrammingError, not an
    OperationalError as SQLite does."""

    async def broken(*args: Any, **kwargs: Any) -> None:
        raise ProgrammingError("SELECT 1", None, DriverError(sqlstate))

    monkeypatch.setattr("fource.server.routes.auth.sign_in", broken)
    response = await sign_in(client)
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


@pytest.mark.parametrize("sqlstate", ["42703", "42P01"])
async def test_postgresqls_missing_column_or_table_on_a_signed_in_call_says_setup_incomplete(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, sqlstate: str
) -> None:
    await sign_in(client)

    async def broken(*args: Any, **kwargs: Any) -> None:
        raise ProgrammingError("SELECT 1", None, DriverError(sqlstate))

    monkeypatch.setattr("fource.server.deps.authenticate", broken)
    response = await client.get("/api/auth/session")
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


async def test_a_second_sign_out_with_the_same_credentials_is_not_authenticated(
    client: httpx.AsyncClient,
) -> None:
    await sign_in(client)
    cookies = dict(client.cookies)
    header = {"X-CSRF-Token": cookies["fource_csrf"]}
    assert (await client.post("/api/auth/signout", headers=header)).status_code == 204
    client.cookies.update(cookies)  # the browser that kept the old cookies
    again = await client.post("/api/auth/signout", headers=header)
    assert (again.status_code, again.json()["error"]["code"]) == (401, "not_authenticated")


async def test_a_failed_sign_in_through_the_api_is_recorded(
    client: httpx.AsyncClient, settings: Settings
) -> None:
    assert (await sign_in(client, "wrong horse battery")).status_code == 401
    database = Database(settings.database_url.get_secret_value())
    try:
        org_id = await database.org_id(settings.org)
        assert org_id is not None
        async with database.org_session(org_id) as session:
            types = [entry.type async for entry in read_entries(session)]
    finally:
        await database.dispose()
    assert types == [EntryType.USER_CREATE, EntryType.SIGNIN_FAILURE]


async def test_the_server_starts_and_stops_on_sqlite_with_no_role_check(
    settings: Settings,
) -> None:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        assert await app.state.database.ping()


class _Store:
    """A live store with a chosen rate limiter, backend name and answer to a ping."""

    def __init__(
        self, limits: RateLimiter | None = None, *, backend: str = "memory", up: bool = True
    ) -> None:
        base = MemoryLive()
        self.backend = backend
        self.cache, self.locks, self.events = base.cache, base.locks, base.events
        self.limits: RateLimiter = limits or base.limits
        self._up = up

    async def ping(self) -> bool:
        return self._up

    async def close(self) -> None:
        return None


class _CloseFails(_Store):
    async def close(self) -> None:
        raise RuntimeError("the live store would not close")


async def test_the_database_is_closed_even_when_the_live_store_fails_to_close(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(settings, live=_CloseFails())
    database: Database = app.state.database
    real_dispose = database.dispose
    disposed: list[bool] = []

    async def dispose() -> None:
        disposed.append(True)
        await real_dispose()

    monkeypatch.setattr(database, "dispose", dispose)
    with pytest.raises(RuntimeError, match="would not close"):
        async with app.router.lifespan_context(app):
            pass
    assert disposed == [True]


async def test_the_model_gateway_is_closed_even_when_the_live_store_fails_to_close(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = open_gateway(settings)
    closed: list[bool] = []

    async def close() -> None:
        closed.append(True)

    monkeypatch.setattr(gateway, "close", close)
    app = create_app(settings, live=_CloseFails(), models=gateway)
    with pytest.raises(RuntimeError, match="would not close"):
        async with app.router.lifespan_context(app):
            pass
    assert closed == [True]


class _Down:
    async def hit(self, org: uuid.UUID, key: str, *, limit: int, window: timedelta) -> Hit:
        raise LiveUnavailable("The live store (Redis) can't be reached.")


async def app_with(settings: Settings, live: Live | None = None, **changes: object) -> FastAPI:
    """An app of its own, with ada@example.com; `changes` are settings."""
    app = create_app(settings.model_copy(update=changes), live=live)
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        await create_user(session, email="ada@example.com", password=PASSWORD, roles=[Role.ADMIN])
    return app


def client_of(app: FastAPI, address: str = "127.0.0.1") -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app, client=(address, 1234))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def entry_types(app: FastAPI, settings: Settings) -> list[str]:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        return [entry.type async for entry in read_entries(session)]


async def test_sign_ins_over_the_limit_get_429_and_one_ledger_entry(settings: Settings) -> None:
    app = await app_with(settings, signin_attempts_per_minute=3)
    async with client_of(app) as client:
        tried = [(await sign_in(client, "wrong horse battery")).status_code for _ in range(3)]
        refused = [await sign_in(client) for _ in range(2)]  # even the right password
    assert tried == [401, 401, 401]
    for response in refused:
        assert (response.status_code, response.json()["error"]["code"]) == (429, "rate_limited")
        assert 1 <= int(response.headers["Retry-After"]) <= 60
    too_many = "Too many attempts from this address. Try again in a minute."
    assert refused[0].json()["error"]["message"] == too_many  # as setup and sign-up say
    failure = EntryType.SIGNIN_FAILURE
    assert await entry_types(app, settings) == [
        EntryType.USER_CREATE,
        failure,
        failure,
        failure,
        EntryType.SIGNIN_THROTTLED,  # once, for the first refusal of the window
    ]
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        throttled = [e async for e in read_entries(session) if e.type == EntryType.SIGNIN_THROTTLED]
    # The address the in-process client has, as a digest: the ledger never holds the address.
    assert throttled[0].inputs_sha256 == client_address_digest(
        "127.0.0.1", settings.secret_key.get_secret_value()
    )
    await app.state.database.dispose()


async def test_each_client_address_has_its_own_limit(settings: Settings) -> None:
    app = await app_with(settings, signin_attempts_per_minute=1)
    async with client_of(app, "10.0.0.1") as first, client_of(app, "10.0.0.2") as second:
        assert (await sign_in(first, "wrong horse battery")).status_code == 401
        assert (await sign_in(first)).status_code == 429
        assert (await sign_in(second)).status_code == 200
    await app.state.database.dispose()


async def test_sign_in_is_paused_when_the_limit_cannot_be_checked(settings: Settings) -> None:
    app = await app_with(settings, _Store(_Down()))
    async with client_of(app) as client:
        response = await sign_in(client)
    code = response.json()["error"]["code"]
    assert (response.status_code, code) == (503, "rate_limit_unavailable")
    paused = "Signing in is paused: the server can't check its rate limit. Try again in a minute."
    assert response.json()["error"]["message"] == paused  # sign-in keeps its words
    assert await entry_types(app, settings) == [EntryType.USER_CREATE]  # nothing else happened
    await app.state.database.dispose()


@pytest.mark.parametrize(
    ("up", "status", "redis"), [(True, 200, "ok"), (False, 503, "unavailable")]
)
async def test_health_reports_a_configured_redis(
    settings: Settings, up: bool, status: int, redis: str
) -> None:
    app = create_app(settings, live=_Store(backend="redis", up=up))
    response = await get_from(app, "/api/health")
    overall = "ok" if up else "unavailable"
    expected = {
        "status": overall,
        "database": "ok",
        "redis": redis,
        "storage": "ok",
        "models": "off",
        "scanner": "off",
    }
    assert (response.status_code, response.json()) == (status, expected)


async def test_health_reports_a_file_store_that_cannot_be_used(
    settings: Settings, tmp_path: Path
) -> None:
    (tmp_path / "taken").write_bytes(b"a file where the folder should be")
    storage = Storage(LocalBlobs(tmp_path / "taken"), max_bytes=1)
    response = await get_from(create_app(settings, storage=storage), "/api/health")
    expected = {
        "status": "unavailable",
        "database": "ok",
        "redis": "off",
        "storage": "unavailable",
        "models": "off",
        "scanner": "off",
    }
    assert (response.status_code, response.json()) == (503, expected)


async def sign_up_as(
    client: httpx.AsyncClient, email: str = "grace@example.com", password: str = PASSWORD
) -> httpx.Response:
    body = {"email": email, "password": password, "name": "Grace"}
    return await client.post("/api/auth/signup", json=body)


async def test_sign_up_answers_as_sign_in_does_with_no_role(settings: Settings) -> None:
    app = await app_with(settings)
    async with client_of(app) as client:
        response = await sign_up_as(client)
        session = await client.get("/api/auth/session")
    assert response.status_code == 200
    user = response.json()["user"]
    assert (user["email"], user["roles"]) == ("grace@example.com", [])
    assert user["display_name"] == "Grace"
    assert response.json()["token"] and response.json()["expires_at"]
    cookies = response.headers.get_list("set-cookie")
    assert [cookie.split("=")[0] for cookie in cookies] == ["fource_token", "fource_csrf"]
    assert "HttpOnly" in cookies[0] and "HttpOnly" not in cookies[1]
    assert (session.status_code, session.json()["roles"]) == (200, [])
    created, signed_in = EntryType.USER_CREATE, EntryType.SIGNIN_SUCCESS
    assert await entry_types(app, settings) == [created, created, signed_in]
    await app.state.database.dispose()


@pytest.mark.parametrize(
    ("email", "password", "status", "code"),
    [
        (" ADA@example.com", PASSWORD, 409, "email_taken"),
        ("grace@example.com", "short", 422, "weak_password"),
        ("grace", PASSWORD, 422, "invalid_email"),
    ],
)
async def test_a_refused_sign_up_says_why(
    client: httpx.AsyncClient, email: str, password: str, status: int, code: str
) -> None:
    response = await sign_up_as(client, email, password)
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    assert password not in response.text


async def test_sign_up_switched_off_is_refused_and_recorded(settings: Settings) -> None:
    app = await app_with(settings, signup="off")
    async with client_of(app, "10.0.0.7") as client:
        response = await sign_up_as(client)
    assert (response.status_code, response.json()["error"]["code"]) == (403, "signup_closed")
    assert await entry_types(app, settings) == [EntryType.USER_CREATE, EntryType.SIGNUP_REFUSED]
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        refused = [e async for e in read_entries(session) if e.type == EntryType.SIGNUP_REFUSED]
    # The address this client has, as a keyed digest: the ledger never holds the address.
    assert refused[0].inputs_sha256 == client_address_digest(
        "10.0.0.7", settings.secret_key.get_secret_value()
    )
    await app.state.database.dispose()


async def test_sign_up_and_sign_in_share_one_budget_per_address(settings: Settings) -> None:
    app = await app_with(settings, signin_attempts_per_minute=2)
    async with client_of(app) as client:
        assert (await sign_up_as(client)).status_code == 200
        assert (await sign_in(client)).status_code == 200
        refused = await sign_up_as(client, "hedy@example.com")
    error = refused.json()["error"]
    assert (refused.status_code, error["code"]) == (429, "rate_limited")
    assert error["message"] == "Too many attempts from this address. Try again in a minute."
    assert (await entry_types(app, settings))[-1] == EntryType.SIGNIN_THROTTLED
    await app.state.database.dispose()


async def test_sign_up_before_the_first_account_is_setup_needed(settings: Settings) -> None:
    app = create_app(settings)
    async with client_of(app) as client:
        response = await sign_up_as(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (409, "setup_needed")


async def test_signing_up_before_the_database_is_set_up_says_so(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"org": "nowhere"}))
    async with client_of(app) as client:
        response = await sign_up_as(client)
    await app.state.database.dispose()
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")


async def test_sign_up_is_paused_when_the_limit_cannot_be_checked(settings: Settings) -> None:
    app = await app_with(settings, _Store(_Down()))
    async with client_of(app) as client:
        response = await sign_up_as(client)
    code = response.json()["error"]["code"]
    assert (response.status_code, code) == (503, "rate_limit_unavailable")
    paused = "Signing up is paused: the server can't check its rate limit. Try again in a minute."
    assert response.json()["error"]["message"] == paused
    assert await entry_types(app, settings) == [EntryType.USER_CREATE]  # nothing else happened
    await app.state.database.dispose()


@pytest.mark.parametrize(("status", "models"), [(200, "ok"), (503, "unavailable")])
async def test_health_reports_the_model_server_but_never_fails_for_it(
    settings: Settings, status: int, models: str
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"data": [{"id": "chat-model"}]})

    served = settings.model_copy(update={"model_server_url": "http://models.test:8080/v1"})
    gateway = open_gateway(served, transport=httpx.MockTransport(answer))
    response = await get_from(create_app(settings, models=gateway), "/api/health")
    await gateway.close()
    assert response.status_code == 200  # a stopped model server leaves the rest of 4CE working
    assert (response.json()["status"], response.json()["models"]) == ("ok", models)


class _Answering:
    """A scanner that answers its ping; health asks it nothing else."""

    name = "clamav"

    async def scan(self, path: Path) -> Scan:
        raise NotImplementedError

    async def ping(self) -> bool:
        return True


@pytest.mark.parametrize(("given", "reported"), [(_Answering(), "ok"), (None, "unavailable")])
async def test_health_reports_the_scanner_but_never_fails_for_it(
    settings: Settings, given: Scanner | None, reported: str
) -> None:
    # Given none, the app opens the one its settings name: clamd, on a port nothing listens on.
    clamd = {"knowledge_scanner": "clamav", "clamav_host": "127.0.0.1", "clamav_port": 1}
    app = create_app(settings.model_copy(update=clamd), scanner=given)
    response = await get_from(app, "/api/health")
    assert response.status_code == 200  # uploads still queue, and their jobs try again
    assert (response.json()["status"], response.json()["scanner"]) == ("ok", reported)
