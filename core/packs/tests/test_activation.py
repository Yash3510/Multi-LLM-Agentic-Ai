"""Activating an installed version: who may, which version, what it checks and what it writes."""

import importlib.util
import shutil
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.common import new_id
from fource.db import Database
from fource.identity import Forbidden, Role, User
from fource.ledger import Entry, read_entries, user_actor
from fource.packs import (
    Changed,
    LoadedPack,
    PackChecks,
    PackNotFound,
    PackNotSigned,
    PackVersion,
    PackVersionActive,
    PackVersionNotFound,
    activate_pack,
    install_pack,
    load_pack,
)

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
FIXTURES = Path(__file__).parent / "fixtures"
_SPEC = importlib.util.spec_from_file_location("fake_checks", FIXTURES / "fake_checks.py")
assert _SPEC is not None and _SPEC.loader is not None
fakes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fakes)
DEPARTMENT, SECTOR = "example-department", "example-sector"
AUTHOR_ONLY = ("  approver:", "  # ")


def load(tmp_path: Path, name: str = DEPARTMENT, *changes: tuple[str, str]) -> LoadedPack:
    """A copy of an example pack, with text changed in its `pack.yaml`."""
    root = Path(shutil.copytree(FIXTURES / "packs" / name, tmp_path / str(new_id()) / name))
    manifest = root / "pack.yaml"
    text = manifest.read_bytes().decode()
    for old, new in changes:
        assert old in text
        text = text.replace(old, new)
    manifest.write_bytes(text.encode())
    return load_pack(root)


async def install(database: Database, org_id: uuid.UUID, *packs: LoadedPack) -> None:
    for pack in packs:
        async with database.org_session(org_id) as session:
            await install_pack(session, pack, by=None)


async def person(database: Database, org_id: uuid.UUID, *roles: Role) -> uuid.UUID:
    async with database.org_session(org_id) as session:
        user = User(email=f"{new_id()}@example.com", password_hash="unused", roles=list(roles))
        session.add(user)
    return user.id


async def activate(
    database: Database,
    org_id: uuid.UUID,
    by: uuid.UUID,
    pack_id: str = DEPARTMENT,
    *,
    checks: PackChecks | None = None,
    version: str | None = None,
) -> Changed:
    checks = checks or PackChecks(verifier=fakes.FakeVerifier())
    async with database.org_session(org_id) as session:
        return await activate_pack(session, pack_id, version=version, by=by, checks=checks)


async def active(database: Database, org_id: uuid.UUID) -> list[tuple[str, str]]:
    async with database.org_session(org_id) as session:
        rows = await session.scalars(select(PackVersion).where(PackVersion.active))
        return sorted((row.pack_id, row.version) for row in rows)


async def entries(database: Database, org_id: uuid.UUID) -> list[Entry]:
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_activating_writes_the_flag_and_its_entry(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    pack = load(tmp_path)
    await install(database, first, pack)
    admin = await person(database, first, Role.ADMIN)
    changed = await activate(database, first, admin)
    [_, entry] = await entries(database, first)
    row = changed.version
    assert (row.version, row.active, row.activated_by) == ("0.3.0", True, admin)
    assert row.activated_at is not None and changed.ledger == entry.seq
    assert await active(database, first) == [(DEPARTMENT, "0.3.0")]
    assert (entry.type, entry.actor) == ("pack.activate", user_actor(admin))
    # The key ids are what the verifier checked, not what the manifest says.
    assert entry.refs == {
        "pack": DEPARTMENT,
        "pack_version": "0.3.0",
        "pack_sha256": pack.sha256,
        "author_key": "ed25519:verified-author",
        "approver_key": "ed25519:verified-approver",
        "tests": "0",
    }


async def test_the_default_verifier_refuses_every_pack(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    with pytest.raises(PackNotSigned, match="WP-PK-03") as caught:
        await activate(database, first, admin, checks=PackChecks())
    assert (caught.value.code, caught.value.status) == ("pack_not_signed", 409)
    assert await active(database, first) == []
    assert len(await entries(database, first)) == 1


async def test_a_pack_without_an_approver_signature_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path, DEPARTMENT, AUTHOR_ONLY))
    admin = await person(database, first, Role.ADMIN)
    verifier = fakes.FakeVerifier()
    with pytest.raises(PackNotSigned, match="signed by its author and an approver"):
        await activate(database, first, admin, checks=PackChecks(verifier=verifier))
    assert verifier.asked == []
    assert await active(database, first) == []


async def test_the_verifier_is_awaited_with_the_activation_session(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    verifier = fakes.FakeVerifier()
    async with database.org_session(first) as session:
        await activate_pack(
            session, DEPARTMENT, version=None, by=admin, checks=PackChecks(verifier=verifier)
        )
        [(given, in_transaction, stored)] = verifier.asked
        assert given is session and in_transaction
    assert (stored.pack_id, stored.version, stored.signatures.keys()) == (
        DEPARTMENT,
        "0.3.0",
        {"author", "approver"},
    )
    assert "signatures" not in stored.manifest and stored.manifest["title"] == "Example Department"
    assert [file.path for file in stored.files] == ["README.md", "pack.yaml"]


@pytest.mark.parametrize("role", [Role.ADMIN, Role.PACK_APPROVER])
async def test_an_admin_or_a_pack_approver_activates(
    orgs: Orgs, tmp_path: Path, role: Role
) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    assert (await activate(database, first, await person(database, first, role))).ledger == 2


async def test_the_actor_is_read_again_and_must_hold_the_role(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    demoted = await person(database, first, Role.ADMIN)
    gone = await person(database, first, Role.ADMIN)
    async with database.org_session(first) as session:
        users = {user.id: user for user in await session.scalars(select(User))}
        users[demoted].roles = [Role.VIEWER]
        users[gone].is_active = False
    viewer = await person(database, first, Role.VIEWER)
    elsewhere = await person(database, second, Role.ADMIN)
    verifier = fakes.FakeVerifier()
    for who in (viewer, demoted, gone, elsewhere):
        with pytest.raises(Forbidden, match="Admin or Pack Approver role") as caught:
            await activate(database, first, who, checks=PackChecks(verifier=verifier))
        assert caught.value.role == "Admin, Pack Approver"
    assert verifier.asked == [] and await active(database, first) == []


async def test_a_pack_or_version_not_installed_is_not_found(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    with pytest.raises(PackNotFound, match="That pack is not installed"):
        await activate(database, first, admin, SECTOR)
    with pytest.raises(PackNotFound):
        await activate(database, second, await person(database, second, Role.ADMIN))
    with pytest.raises(PackVersionNotFound, match="0.4.0 is not installed") as caught:
        await activate(database, first, admin, version="0.4.0")
    assert (caught.value.code, caught.value.status) == ("pack_version_not_found", 404)


async def test_the_newest_version_is_activated_by_default(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.10.0"))
    older = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.9.0"))
    await install(database, first, newer, older)
    await activate(database, first, await person(database, first, Role.ADMIN))
    assert await active(database, first) == [(DEPARTMENT, "0.10.0")]


async def test_activating_the_active_version_writes_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    # Even with nothing to check signatures: there is nothing to turn on.
    again = await activate(database, first, admin, checks=PackChecks())
    assert (again.ledger, again.version.version) == (None, "0.3.0")
    assert len(await entries(database, first)) == 2


async def test_another_version_while_one_is_active_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    newer = load(tmp_path, DEPARTMENT, ("version: 0.3.0", "version: 0.4.0"))
    await install(database, first, load(tmp_path))
    admin = await person(database, first, Role.ADMIN)
    await activate(database, first, admin)
    await install(database, first, newer)
    refusal = "0.3.0 is active. Retire it first, then activate 0.4.0."
    with pytest.raises(PackVersionActive, match=refusal) as caught:
        await activate(database, first, admin)
    assert (caught.value.code, caught.value.status) == ("pack_version_active", 409)
    assert await active(database, first) == [(DEPARTMENT, "0.3.0")]
    assert len(await entries(database, first)) == 3
