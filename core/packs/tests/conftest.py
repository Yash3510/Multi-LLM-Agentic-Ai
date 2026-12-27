import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from pathlib import Path

import pytest

from fource.db import Base, Database, Org
from fource.ledger import LedgerEntry
from fource.packs import PackVersion, PackVersionFile

# Importing them puts their tables on Base.metadata; the pack models bring the users table
# with them.
TABLES = (LedgerEntry, PackVersion, PackVersionFile)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def orgs(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID, uuid.UUID]]:
    """A SQLite database with every table and two organisations."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'packs.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    first, second = Org(slug="first", name="First"), Org(slug="second", name="Second")
    async with database.session() as session:
        session.add_all([first, second])
        await session.commit()
    yield database, first.id, second.id
    await database.dispose()


@pytest.fixture
def write_pack() -> Callable[[Path, Mapping[str, str | bytes]], Path]:
    """Writes a pack folder: each file by its path inside the folder."""

    def write(root: Path, files: Mapping[str, str | bytes]) -> Path:
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode() if isinstance(content, str) else content)
        return root

    return write
