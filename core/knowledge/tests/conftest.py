import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from fource.db import Base, Database, Org
from fource.jobs import Job
from fource.knowledge import Collection, Document, DocumentPage
from fource.ledger import LedgerEntry
from fource.storage import LocalBlobs, Storage, StoredFile

# Importing them puts their tables on Base.metadata; the knowledge models bring the users table
# with them.
TABLES = (Job, LedgerEntry, StoredFile, Collection, Document, DocumentPage)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def orgs(tmp_path: Path) -> AsyncIterator[tuple[Database, uuid.UUID, uuid.UUID]]:
    """A SQLite database with every table and two organisations."""
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'knowledge.db').as_posix()}")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    first, second = Org(slug="first", name="First"), Org(slug="second", name="Second")
    async with database.session() as session:
        session.add_all([first, second])
        await session.commit()
    yield database, first.id, second.id
    await database.dispose()


@pytest.fixture
async def storage(tmp_path: Path) -> AsyncIterator[Storage]:
    """A file store in this test's folder."""
    store = Storage(LocalBlobs(tmp_path / "files"), max_bytes=10_000_000)
    yield store
    await store.close()
