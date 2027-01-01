"""The registry's routes: every approved account reads the installed packs."""

import shutil
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path

import anyio
import httpx
import pytest
from fastapi import FastAPI

from fource.common import Settings
from fource.db import Database, Org
from fource.identity import Role, create_user
from fource.packs import LoadedPack, install_pack, installed_versions, load_pack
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


def refusal(response: httpx.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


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
    paths = (PACKS, f"{PACKS}/{SECTOR}")
    signed_out = [refusal(await client.get(path)) for path in paths]
    await sign_in(client, "bo")
    waiting = [refusal(await client.get(path)) for path in paths]
    assert signed_out == [(401, "not_authenticated")] * 2
    assert waiting == [(403, "approval_pending")] * 2


async def test_before_the_pack_tables_exist_the_routes_say_so(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "ada")
    url = settings.database_url.get_secret_value()
    await anyio.to_thread.run_sync(downgrade, url, "0011")
    for path in (PACKS, f"{PACKS}/{SECTOR}"):
        assert refusal(await client.get(path)) == (503, "setup_incomplete")


async def test_one_pack_adds_what_the_list_leaves_out(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    pack = example(SECTOR)
    await install(app, settings, pack)
    await sign_in(client, "ada")
    [listed] = (await client.get(PACKS)).json()["packs"]
    response = await client.get(f"{PACKS}/{SECTOR}")
    assert response.status_code == 200
    found = response.json()
    [version] = found["versions"]
    assert found == listed | {
        "locales": ["en-IN"],
        "min_profile": None,
        "sha256": pack.sha256,
        "rule_packs": [
            {
                "id": f"{SECTOR}/example-rules",
                "title": "Example rules",
                "effective_from": "2026-10-01",
                "approved": True,
                "missing_reading": "NO DATA",
                "tests": 2,
                "rules": [
                    {"id": "R1", "type": "band", "parameter": "length", "clauses": ["1.1", "1.2"]}
                ],
            }
        ],
        "versions": [version],
    }
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        [row] = await installed_versions(session)
    assert datetime.fromisoformat(version.pop("installed_at")) == row.created_at
    assert row.install_seq is not None
    assert version == {
        "version": "0.3.0",
        "sha256": pack.sha256,
        "ledger": row.install_seq,
        "active": False,
    }


async def test_an_unsigned_pack_says_it_has_no_signature(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, tmp_path: Path
) -> None:
    copy = Path(shutil.copytree(FIXTURES / DEPARTMENT, tmp_path / DEPARTMENT))
    manifest = copy / "pack.yaml"
    manifest.write_bytes(manifest.read_bytes().split(b"signatures:")[0])
    await install(app, settings, load_pack(copy))
    await sign_in(client, "ada")
    found = (await client.get(f"{PACKS}/{DEPARTMENT}")).json()
    assert found["signatures"] == {"author": None, "approver": None}
    assert found["rule_packs"] == []


async def test_a_pack_that_is_not_installed_is_not_found(client: httpx.AsyncClient) -> None:
    await sign_in(client, "ada")
    response = await client.get(f"{PACKS}/{SECTOR}")
    expected = {"code": "pack_not_found", "message": "That pack is not installed."}
    assert (response.status_code, response.json()) == (404, {"error": expected})


async def test_another_organisations_packs_are_never_shown(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    database: Database = app.state.database
    async with database.session() as session:
        other = Org(slug="other", name="Other")
        session.add(other)
        await session.commit()
    async with database.org_session(other.id) as session:
        await install_pack(session, example(SECTOR), by=None)
    await sign_in(client, "ada")
    listed = await client.get(PACKS)
    assert (listed.status_code, listed.json()) == (200, {"packs": [], "may_activate": False})
    assert refusal(await client.get(f"{PACKS}/{SECTOR}")) == (404, "pack_not_found")


async def test_the_contract_declares_the_error_envelope_for_the_pack_routes(
    app: FastAPI,
) -> None:
    paths = app.openapi()["paths"]
    declared = {
        PACKS: ["401", "403", "503"],
        PACKS + "/{pack_id}": ["401", "403", "404", "422", "503"],
    }
    for path, statuses in declared.items():
        responses = paths[path]["get"]["responses"]
        assert sorted(responses) == ["200", *statuses]
        for status in statuses:
            schema = responses[status]["content"]["application/json"]["schema"]
            assert schema["$ref"] == "#/components/schemas/ErrorOut"
