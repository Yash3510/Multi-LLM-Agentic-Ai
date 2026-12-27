"""Installing a version stores it with its files and writes its entry, once."""

import asyncio
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.common import new_id
from fource.db import Base, Database
from fource.identity import User
from fource.ledger import Entry, read_entries, user_actor
from fource.packs import (
    Installed,
    LoadedPack,
    PackVersion,
    PackVersionConflict,
    PackVersionFile,
    install_pack,
    load_pack,
)

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
PACKS = Path(__file__).parent / "fixtures" / "packs"


def load(
    tmp_path: Path, name: str = "example-department", edit: Callable[[str], str] = str
) -> LoadedPack:
    """A copy of an example pack, its `pack.yaml` changed by `edit`."""
    root = Path(shutil.copytree(PACKS / name, tmp_path / str(new_id()) / name))
    manifest = root / "pack.yaml"
    manifest.write_bytes(edit(manifest.read_bytes().decode()).encode())
    return load_pack(root)


def unsigned(manifest: str) -> str:
    return manifest.split("signatures:")[0]


async def install(
    database: Database, org_id: uuid.UUID, pack: LoadedPack, by: uuid.UUID | None = None
) -> Installed:
    async with database.org_session(org_id) as session:
        return await install_pack(session, pack, by=by)


async def rows[Row: Base](database: Database, org_id: uuid.UUID, table: type[Row]) -> list[Row]:
    async with database.org_session(org_id) as session:
        return list(await session.scalars(select(table)))


async def entries(database: Database, org_id: uuid.UUID) -> list[Entry]:
    async with database.org_session(org_id) as session:
        return [entry async for entry in read_entries(session)]


async def test_a_new_version_is_stored_with_its_files_and_entry(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    pack = load(tmp_path, "example-sector")
    installed = await install(database, first, pack)
    [row] = await rows(database, first, PackVersion)
    [entry] = await entries(database, first)
    assert (installed.change, installed.version.id) == ("new", row.id)
    assert (row.pack_id, row.version, row.kind, row.risk_tier) == (
        "example-sector",
        "0.3.0",
        "sector",
        2,
    )
    assert (row.sha256, row.active, row.installed_by) == (pack.sha256, False, None)
    assert row.install_seq == entry.seq
    signed = pack.manifest["signatures"]
    assert row.manifest | {"signatures": signed} == pack.manifest
    assert "signatures" not in row.manifest and row.signatures == signed
    assert row.rule_packs == list(pack.rule_packs)
    assert (row.file_count, row.size_bytes) == (3, sum(len(file.data) for file in pack.files))
    files = await rows(database, first, PackVersionFile)
    assert {(f.version_id, f.path, f.size, f.sha256, f.content) for f in files} == {
        (row.id, file.path, len(file.data), file.sha256, file.data) for file in pack.files
    }
    assert (entry.type, entry.actor) == ("pack.install", "system")
    assert entry.refs == {
        "pack": "example-sector",
        "pack_version": "0.3.0",
        "pack_sha256": pack.sha256,
        "files": "3",
        "author_key": "ed25519:example-author",
        "approver_key": "ed25519:example-approver",
    }


async def test_an_unsigned_pack_installs(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    installed = await install(database, first, load(tmp_path, edit=unsigned))
    [entry] = await entries(database, first)
    assert installed.version.signatures == {}
    # A ref holds text only, so the entry has no key ref for a signature that isn't there.
    assert sorted(entry.refs) == ["files", "pack", "pack_sha256", "pack_version"]


async def test_a_person_who_installs_is_the_entrys_actor(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    async with database.org_session(first) as session:
        user = User(email="admin@example.com", password_hash="unused")
        session.add(user)
    installed = await install(database, first, load(tmp_path), by=user.id)
    [entry] = await entries(database, first)
    assert (installed.version.installed_by, entry.actor) == (user.id, user_actor(user.id))


async def test_the_same_version_again_changes_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    installed = await install(database, first, load(tmp_path))
    again = await install(database, first, load(tmp_path))
    assert (again.change, again.version.id) == ("none", installed.version.id)
    assert len(await rows(database, first, PackVersion)) == 1
    assert len(await entries(database, first)) == 1


async def test_the_same_version_with_other_content_is_refused(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    await install(database, first, load(tmp_path))
    other = load(tmp_path, edit=lambda text: text.replace("Example Department", "Example Office"))
    with pytest.raises(PackVersionConflict, match="Give the changed pack a new version"):
        await install(database, first, other)
    assert len(await rows(database, first, PackVersion)) == 1
    assert len(await entries(database, first)) == 1


async def test_installs_at_once_take_turns(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    pack = load(tmp_path)
    both = await asyncio.gather(install(database, first, pack), install(database, first, pack))
    assert sorted(installed.change for installed in both) == ["new", "none"]
    assert len(await rows(database, first, PackVersion)) == 1
    assert len(await entries(database, first)) == 1


async def test_another_organisation_sees_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path))
    assert await rows(database, second, PackVersion) == []
    assert (await install(database, second, load(tmp_path))).change == "new"
    assert len(await entries(database, second)) == 1
