"""The registry's reads: one summary per pack and one pack in full, per organisation."""

import shutil
import uuid
from collections.abc import Mapping
from pathlib import Path

import pytest
from sqlalchemy import select

from fource.common import new_id
from fource.db import Database
from fource.packs import (
    LoadedPack,
    PackSummary,
    PackVersion,
    install_pack,
    list_packs,
    load_pack,
)

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
PACKS = Path(__file__).parent / "fixtures" / "packs"
DEPARTMENT, SECTOR = "example-department", "example-sector"
OLDER = ("version: 0.3.0", "version: 0.9.0")
NEWER = ("version: 0.3.0", "version: 0.10.0")


def load(
    tmp_path: Path, name: str, *changes: tuple[str, str], files: Mapping[str, str] | None = None
) -> LoadedPack:
    """A copy of an example pack, with text changed in its `pack.yaml` and files written."""
    root = Path(shutil.copytree(PACKS / name, tmp_path / str(new_id()) / name))
    manifest = root / "pack.yaml"
    text = manifest.read_bytes().decode()
    for old, new in changes:
        assert old in text
        text = text.replace(old, new)
    manifest.write_bytes(text.encode())
    for path, content in (files or {}).items():
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_bytes(content.encode())
    return load_pack(root)


async def install(database: Database, org_id: uuid.UUID, *packs: LoadedPack) -> None:
    for pack in packs:
        async with database.org_session(org_id) as session:
            await install_pack(session, pack, by=None)


async def activate(database: Database, org_id: uuid.UUID, pack_id: str, version: str) -> None:
    """Sets the flag on the row itself: activation isn't built yet."""
    async with database.org_session(org_id) as session:
        found = await session.scalars(
            select(PackVersion).where(
                PackVersion.pack_id == pack_id, PackVersion.version == version
            )
        )
        found.one().active = True


async def listed(database: Database, org_id: uuid.UUID) -> list[PackSummary]:
    async with database.org_session(org_id) as session:
        return await list_packs(session)


async def test_one_summary_per_pack_by_id_with_the_newest_version(
    orgs: Orgs, tmp_path: Path
) -> None:
    database, first, _ = orgs
    await install(
        database,
        first,
        load(tmp_path, SECTOR),
        load(tmp_path, DEPARTMENT, NEWER),
        load(tmp_path, DEPARTMENT, OLDER),
    )
    found = await listed(database, first)
    assert [(p.id, p.version, p.active, p.versions_installed) for p in found] == [
        (DEPARTMENT, "0.10.0", False, 2),
        (SECTOR, "0.3.0", False, 1),
    ]


async def test_the_active_version_is_the_one_described(orgs: Orgs, tmp_path: Path) -> None:
    database, first, _ = orgs
    renamed = ("title: Example Department", "title: Example Office")
    await install(
        database,
        first,
        load(tmp_path, DEPARTMENT, OLDER),
        load(tmp_path, DEPARTMENT, NEWER, renamed),
    )
    await activate(database, first, DEPARTMENT, "0.9.0")
    [found] = await listed(database, first)
    assert (found.version, found.title, found.active, found.versions_installed) == (
        "0.9.0",
        "Example Department",
        True,
        2,
    )


async def test_another_organisation_lists_nothing(orgs: Orgs, tmp_path: Path) -> None:
    database, first, second = orgs
    await install(database, first, load(tmp_path, DEPARTMENT))
    assert await listed(database, second) == []
