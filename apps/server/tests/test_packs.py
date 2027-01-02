"""The pack routes: every approved account reads the installed packs, and an Admin or a Pack
Approver turns one on or off."""

import importlib.util
import shutil
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path

import anyio
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import update

from fource.common import Settings, new_id
from fource.db import Database, Org
from fource.identity import Role, create_user
from fource.ledger import read_entries
from fource.packs import (
    LoadedPack,
    PackChecks,
    PackVersion,
    install_pack,
    installed_versions,
    load_pack,
)
from fource.server.main import create_app
from fource.server.migrate import downgrade

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
PACKS = "/api/packs"
TEST_DATA = Path(__file__).parents[3] / "core/packs/tests/fixtures"
FIXTURES = TEST_DATA / "packs"
_SPEC = importlib.util.spec_from_file_location("fake_checks", TEST_DATA / "fake_checks.py")
assert _SPEC is not None and _SPEC.loader is not None
fakes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fakes)
DEPARTMENT, SECTOR = "example-department", "example-sector"


def checking(failing: tuple[int, ...] = (), silent: bool = False) -> PackChecks:
    """Stand-ins for the verifier and the rules runner: they pass unless told otherwise."""
    runner = fakes.FakeRunner("rules", failing, silent)
    return PackChecks(verifier=fakes.FakeVerifier(), runners={"rules": runner})


@pytest.fixture
def checks() -> PackChecks:
    return checking()


@pytest.fixture
async def app(settings: Settings, checks: PackChecks) -> AsyncIterator[FastAPI]:
    """Zoe, an Admin; Pam, a Pack Approver; Ada, a Viewer; Bo, with no role. The in-process
    transport sends no lifespan events, so the engine is closed here."""
    app = create_app(settings, packs=checks)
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


# PostgreSQL text can't hold a NUL, and SQLite must answer the same.
@pytest.mark.parametrize("pack_id", [SECTOR, "%00"])
async def test_a_pack_that_is_not_installed_is_not_found(
    client: httpx.AsyncClient, pack_id: str
) -> None:
    await sign_in(client, "ada")
    response = await client.get(f"{PACKS}/{pack_id}")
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


async def set_active(
    client: httpx.AsyncClient, pack_id: str, active: object, version: str | None = None
) -> httpx.Response:
    body = {"active": active} | ({} if version is None else {"version": version})
    headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    return await client.patch(f"{PACKS}/{pack_id}", json=body, headers=headers)


async def written(app: FastAPI, settings: Settings) -> list[tuple[int, str]]:
    """The number and type of every ledger entry about a pack."""
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        return [
            (entry.seq, entry.type)
            async for entry in read_entries(session)
            if entry.type.startswith("pack.")
        ]


async def test_an_admin_activates_and_a_pack_approver_retires(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await install(app, settings, example(DEPARTMENT), example(SECTOR))
    await sign_in(client, "zoe")
    first = await set_active(client, DEPARTMENT, True)
    assert first.status_code == 200
    # The pack as the registry now reads it, and the number of the entry.
    assert first.json()["pack"] == (await client.get(PACKS)).json()["packs"][0]
    assert first.json()["pack"]["active"] is True
    assert (first.json()["ledger"], "pack.activate") == (await written(app, settings))[-1]
    again = await set_active(client, DEPARTMENT, True, "0.3.0")
    assert (again.status_code, again.json()["ledger"]) == (200, None)
    assert (await set_active(client, SECTOR, True)).json()["pack"]["tests"]["state"] == "passed"
    await sign_in(client, "pam")
    retired = (await set_active(client, SECTOR, False)).json()
    assert retired["pack"]["active"] is False
    assert (retired["ledger"], "pack.retire") == (await written(app, settings))[-1]
    assert (await set_active(client, SECTOR, False)).json()["ledger"] is None


async def test_only_an_admin_or_a_pack_approver_turns_a_pack_on_or_off(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await install(app, settings, example(DEPARTMENT))
    await sign_in(client, "ada")
    for active in (True, False):
        response = await set_active(client, DEPARTMENT, active)
        assert refusal(response) == (403, "forbidden")
        assert response.json()["error"]["role"] == "Admin, Pack Approver"
    # Refused by the route's guard, before the body's fields are checked.
    headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    unread = await client.patch(f"{PACKS}/{DEPARTMENT}", json={}, headers=headers)
    assert refusal(unread) == (403, "forbidden")
    await sign_in(client, "bo")
    assert refusal(await set_active(client, DEPARTMENT, True)) == (403, "approval_pending")
    client.cookies.clear()
    signed_out = await client.patch(f"{PACKS}/{DEPARTMENT}", json={"active": True})
    assert refusal(signed_out) == (401, "not_authenticated")
    assert [kind for _, kind in await written(app, settings)] == ["pack.install"]


async def test_turning_a_pack_on_needs_the_csrf_header(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await install(app, settings, example(DEPARTMENT))
    await sign_in(client, "zoe")
    response = await client.patch(f"{PACKS}/{DEPARTMENT}", json={"active": True})
    assert refusal(response) == (403, "csrf_failed")
    assert [kind for _, kind in await written(app, settings)] == ["pack.install"]


@pytest.mark.parametrize(
    "body", [{}, {"active": None}, {"active": True, "version": "1.2"}, {"version": "0.3.0"}]
)
async def test_a_body_that_says_no_state_or_no_version_is_refused(
    client: httpx.AsyncClient, body: dict[str, object]
) -> None:
    await sign_in(client, "zoe")
    headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    response = await client.patch(f"{PACKS}/{SECTOR}", json=body, headers=headers)
    assert refusal(response) == (422, "validation_failed")


def changed_copy(tmp_path: Path, name: str, file: str, old: str, new: str) -> LoadedPack:
    """A copy of an example pack, with text changed in one of its files."""
    copy = Path(shutil.copytree(FIXTURES / name, tmp_path / str(new_id()) / name))
    changed = copy / file
    text = changed.read_bytes().decode()
    assert old in text
    changed.write_bytes(text.replace(old, new).encode())
    return load_pack(copy)


async def refused(
    client: httpx.AsyncClient, pack_id: str, active: bool, version: str | None = None
) -> tuple[int, str, str]:
    response = await set_active(client, pack_id, active, version)
    error = response.json()["error"]
    return response.status_code, error["code"], error["message"]


async def test_the_server_as_shipped_activates_no_pack(app: FastAPI, settings: Settings) -> None:
    await install(app, settings, example(DEPARTMENT))
    shipped = create_app(settings)  # no checks of its own
    transport = httpx.ASGITransport(app=shipped)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await sign_in(client, "zoe")
        assert await refused(client, DEPARTMENT, True) == (
            409,
            "pack_not_signed",
            "Pack signatures can't be checked until signing is built (WP-PK-03).",
        )
    await shipped.state.database.dispose()
    assert [kind for _, kind in await written(app, settings)] == ["pack.install"]


async def test_each_refusal_says_why_in_a_sentence(
    app: FastAPI,
    settings: Settings,
    client: httpx.AsyncClient,
    tmp_path: Path,
) -> None:
    await install(app, settings, example(DEPARTMENT), example(SECTOR))
    await sign_in(client, "zoe")
    assert await refused(client, "example-other", True) == (
        404,
        "pack_not_found",
        "That pack is not installed.",
    )
    assert await refused(client, SECTOR, True, "9.9.9") == (
        404,
        "pack_version_not_found",
        "example-sector 9.9.9 is not installed.",
    )
    assert await refused(client, SECTOR, True) == (
        409,
        "pack_needs",
        "Activate example-department >=0.2 <1.0 first.",
    )
    assert (await set_active(client, DEPARTMENT, True)).status_code == 200
    app.state.packs = checking(failing=(2,))
    assert await refused(client, SECTOR, True) == (
        409,
        "pack_tests_failed",
        "This pack fails 1 of its 2 tests: example-rules test 2.",
    )
    app.state.packs = checking(silent=True)
    assert await refused(client, SECTOR, True) == (
        409,
        "pack_tests_cannot_run",
        "This pack's rule tests gave no result, so it can't be activated.",
    )
    app.state.packs = checking()
    assert (await set_active(client, SECTOR, True)).status_code == 200
    assert await refused(client, DEPARTMENT, False) == (
        409,
        "pack_needed_by",
        "example-sector needs it. Retire that first.",
    )
    newer = changed_copy(tmp_path, DEPARTMENT, "pack.yaml", "version: 0.3.0", "version: 0.4.0")
    await install(app, settings, newer)
    assert await refused(client, DEPARTMENT, True) == (
        409,
        "pack_version_active",
        "example-department 0.3.0 is active. Retire it first, then activate 0.4.0.",
    )


async def test_a_rule_pack_with_no_approver_keeps_its_pack_off(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, tmp_path: Path
) -> None:
    rules = "rules/example-rules.yaml"
    unapproved = changed_copy(tmp_path, SECTOR, rules, "approved_by: approver@site", "")
    await install(app, settings, unapproved)
    await sign_in(client, "zoe")
    assert await refused(client, SECTOR, True) == (
        409,
        "pack_rules_not_approved",
        "Rule pack example-rules has no approver yet, so this pack can't be activated.",
    )


async def test_a_pack_changed_since_it_was_installed_stays_off(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await install(app, settings, example(DEPARTMENT))
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        # A column the server may update, so that it no longer says what the files do.
        await session.execute(update(PackVersion).values(risk_tier=3))
    await sign_in(client, "zoe")
    assert await refused(client, DEPARTMENT, True) == (
        409,
        "pack_altered",
        "The stored copy of example-department 0.3.0 has changed since it was installed,"
        " so it can't be activated.",
    )


async def test_before_the_pack_tables_exist_turning_one_on_says_so(
    settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "zoe")
    url = settings.database_url.get_secret_value()
    await anyio.to_thread.run_sync(downgrade, url, "0011")
    for active in (True, False):
        response = await set_active(client, SECTOR, active)
        assert refusal(response) == (503, "setup_incomplete")


async def test_the_contract_declares_the_error_envelope_for_turning_a_pack_on_or_off(
    app: FastAPI,
) -> None:
    responses = app.openapi()["paths"][PACKS + "/{pack_id}"]["patch"]["responses"]
    statuses = ["401", "403", "404", "409", "422", "503"]
    assert sorted(responses) == ["200", *statuses]
    for status in statuses:
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema["$ref"] == "#/components/schemas/ErrorOut"


async def test_a_pack_whose_version_column_is_damaged_can_still_be_turned_off(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await install(app, settings, example(DEPARTMENT))
    await sign_in(client, "zoe")
    assert (await set_active(client, DEPARTMENT, True)).status_code == 200
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        await session.execute(update(PackVersion).values(version="tampered"))
    retired = await set_active(client, DEPARTMENT, False)
    assert retired.status_code == 200
    assert (retired.json()["pack"]["version"], retired.json()["pack"]["active"]) == (
        "tampered",
        False,
    )
    [listed] = (await client.get(PACKS)).json()["packs"]
    assert listed == retired.json()["pack"]
    assert (await client.get(f"{PACKS}/{DEPARTMENT}")).status_code == 200
