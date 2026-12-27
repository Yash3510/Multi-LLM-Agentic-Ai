import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from fource.common import new_id
from fource.db import Base, Database
from fource.packs import PackVersion, PackVersionFile

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
SHA = "a" * 64


async def add(database: Database, org_id: uuid.UUID, row: Base) -> None:
    """One row in its own transaction, so a refused one leaves the rest in place."""
    async with database.org_session(org_id) as session:
        session.add(row)


async def a_version(database: Database, org_id: uuid.UUID, **values: object) -> uuid.UUID:
    version_id = new_id()
    row = PackVersion(
        id=version_id,
        pack_id="example-department",
        version="0.1.0",
        sha256=SHA,
        kind="cross",
        risk_tier=1,
        manifest={},
        signatures={},
        rule_packs=[],
        file_count=1,
        size_bytes=1,
    )
    for column, value in values.items():
        setattr(row, column, value)
    await add(database, org_id, row)
    return version_id


async def test_a_version_is_installed_once_per_organisation(orgs: Orgs) -> None:
    database, first, second = orgs
    await a_version(database, first)
    await a_version(database, second, kind="sector", risk_tier=3)
    await a_version(database, first, version="0.2.0")
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await a_version(database, first)


async def test_one_active_version_per_pack(orgs: Orgs) -> None:
    database, first, second = orgs
    await a_version(database, first, active=True)
    await a_version(database, first, version="0.2.0")
    await a_version(database, first, pack_id="example-sector", active=True)
    await a_version(database, second, active=True)
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await a_version(database, first, version="0.3.0", active=True)


@pytest.mark.parametrize(
    ("column", "value"), [("kind", "other"), ("risk_tier", 0), ("risk_tier", 4)]
)
async def test_kind_and_tier_are_checked(orgs: Orgs, column: str, value: object) -> None:
    database, first, _ = orgs
    with pytest.raises(IntegrityError, match=f"pack_versions_{column}"):
        await a_version(database, first, **{column: value})


async def test_a_path_is_unique_within_a_version(orgs: Orgs) -> None:
    database, first, _ = orgs
    version_id = await a_version(database, first)
    other_id = await a_version(database, first, version="0.2.0")

    def file(of: uuid.UUID) -> PackVersionFile:
        return PackVersionFile(version_id=of, path="pack.yaml", size=1, sha256=SHA, content=b"x")

    await add(database, first, file(version_id))
    await add(database, first, file(other_id))
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await add(database, first, file(version_id))
