"""The registry's routes: every approved account reads the installed packs."""

from collections.abc import AsyncIterator
from pathlib import Path

import anyio
import httpx
import pytest
from fastapi import FastAPI

from fource.common import Settings
from fource.db import Database
from fource.identity import Role, create_user
from fource.packs import LoadedPack, install_pack, load_pack
from fource.server.main import create_app
from fource.server.migrate import downgrade

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
PACKS = "/api/packs"
FIXTURES = Path(__file__).parents[3] / "core/packs/tests/fixtures/packs"
DEPARTMENT, SECTOR = "example-department", "example-sector"


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    """Zoe, an Admin; Pam, a Pack Approver; Ada, a Viewer; Bo, with no role. The in-process
    transport sends no lifespan events, so the engine is closed here."""
    app = create_app(settings)
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    roles = {"zoe": [Role.ADMIN], "pam": [Role.PACK_APPROVER], "ada": [Role.VIEWER], "bo": []}
    async with database.org_session(org_id) as session:
        for name, held in roles.items():
            email = f"{name}@example.com"
            await create_user(session, email=email, password=PASSWORD, roles=held)
    yield app
    await database.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def sign_in(client: httpx.AsyncClient, name: str) -> None:
    client.cookies.clear()
    body = {"email": f"{name}@example.com", "password": PASSWORD}
    assert (await client.post("/api/auth/signin", json=body)).status_code == 200


async def install(app: FastAPI, settings: Settings, *packs: LoadedPack) -> None:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    for pack in packs:
        async with database.org_session(org_id) as session:
            await install_pack(session, pack, by=None)


def example(name: str) -> LoadedPack:
    return load_pack(FIXTURES / name)


@pytest.mark.parametrize(("name", "may"), [("zoe", True), ("pam", True), ("ada", False)])
async def test_every_approved_account_lists_the_packs(
    client: httpx.AsyncClient, name: str, may: bool
) -> None:
    await sign_in(client, name)
    response = await client.get(PACKS)
    assert (response.status_code, response.json()) == (200, {"packs": [], "may_activate": may})


async def test_the_list_gives_every_field_of_a_pack(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await install(app, settings, example(SECTOR), example(DEPARTMENT))
    await sign_in(client, "ada")
    department, sector = (await client.get(PACKS)).json()["packs"]
    assert sector == {
        "id": SECTOR,
        "title": "Example Sector",
        "summary": "Decisions about example records against an example rulebook.",
        "kind": "sector",
        "risk_tier": 2,
        "version": "0.3.0",
        "active": False,
        "versions_installed": 1,
        "depends": [{"id": DEPARTMENT, "version": ">=0.2 <1.0"}],
        "locale": "en-IN",
        "subjects": [{"id": f"{SECTOR}/record", "label": "Record"}],
        "roles": [{"id": f"{SECTOR}/preparer", "label": "Preparer", "core_role": "Author"}],
        "signatures": {
            "author": {"key": "ed25519:example-author", "signed_at": "2026-10-12T10:00:00Z"},
            "approver": {"key": "ed25519:example-approver", "signed_at": "2026-10-12T11:00:00Z"},
        },
        "verified": False,
        "tests": {"total": 2, "state": "not_run"},
    }
    assert (department["id"], department["kind"], department["depends"]) == (
        DEPARTMENT,
        "cross",
        [],
    )
    assert department["tests"] == {"total": 0, "state": "none"}


async def test_a_waiting_account_and_a_signed_out_one_read_no_packs(
    client: httpx.AsyncClient,
) -> None:
    signed_out = await client.get(PACKS)
    await sign_in(client, "bo")
    waiting = await client.get(PACKS)
    assert (signed_out.status_code, signed_out.json()["error"]["code"]) == (
        401,
        "not_authenticated",
    )
    assert (waiting.status_code, waiting.json()["error"]["code"]) == (403, "approval_pending")


async def test_before_the_pack_tables_exist_the_list_says_so(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "ada")
    url = settings.database_url.get_secret_value()
    await anyio.to_thread.run_sync(downgrade, url, "0011")
    response = await client.get(PACKS)
    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")
