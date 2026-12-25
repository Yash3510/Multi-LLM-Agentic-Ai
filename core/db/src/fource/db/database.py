import hashlib
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, cast

from sqlalchemy import Connection, event, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import (
    InstanceState,
    ORMExecuteState,
    Session,
    SessionTransaction,
    with_loader_criteria,
)

from fource.common import FourceError
from fource.db.models import Org, OrgScoped


class CrossOrgWrite(FourceError):
    code = "cross_org_write"
    status = 403


class ScopedSession(Session):
    """A session confined to the organisation in info["org_id"]: reads are filtered, new rows
    are stamped, and rows of another organisation can't be written. On PostgreSQL the same
    organisation is also set for row-level security, the backstop if code forgets."""


@event.listens_for(ScopedSession, "do_orm_execute")
def _confine(state: ORMExecuteState) -> None:
    org_id = state.session.info.get("org_id")
    if org_id is None or state.is_column_load:
        return
    if state.is_select or state.is_update or state.is_delete:
        state.statement = state.statement.options(
            with_loader_criteria(OrgScoped, lambda cls: cls.org_id == org_id, include_aliases=True)
        )


@event.listens_for(ScopedSession, "before_flush")
def _stamp(session: Session, flush_context: Any, instances: Any) -> None:
    org_id = session.info.get("org_id")
    if org_id is None:
        return
    for row in [*session.new, *session.dirty]:
        if isinstance(row, OrgScoped):
            # The mapping says UUID, but a new row's org_id is None until something sets it.
            current = cast("uuid.UUID | None", row.org_id)
            if current is None:
                row.org_id = org_id
            elif current != org_id:
                raise CrossOrgWrite("A record can only be written within its own organisation.")
    # A deleted row is never stamped: it must already belong to this organisation.
    for row in session.deleted:
        if isinstance(row, OrgScoped) and row.org_id != org_id:
            raise CrossOrgWrite("A record can only be deleted within its own organisation.")
    # Setting org_id before the flush hides where a stored row came from, so a changed or
    # deleted row must also have been loaded from this organisation.
    for row in [*session.dirty, *session.deleted]:
        if isinstance(row, OrgScoped) and _loaded_org_id(row) != org_id:
            raise CrossOrgWrite(
                "A record can only be changed or deleted within its own organisation."
            )


def _loaded_org_id(row: OrgScoped) -> uuid.UUID | None:
    """The organisation a stored row was loaded with, or None when that can't be told.

    A changed org_id keeps its old value in the history. If the old value was never loaded
    (the row was expired), the row can't be shown to have been this organisation's, so None.
    """
    # raiseerr=True is the default, spelled out so the typed result isn't Optional.
    state: InstanceState[OrgScoped] = inspect(row, raiseerr=True)
    history = state.attrs.org_id.history
    if history.deleted:
        return history.deleted[0]
    if history.added:
        return None
    if history.unchanged:
        return history.unchanged[0]
    # Not loaded and not changed: whatever the database holds is what it was loaded with.
    return row.org_id


@event.listens_for(ScopedSession, "after_begin")
def _set_org_for_row_security(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    org_id = session.info.get("org_id")
    if org_id is not None and connection.dialect.name == "postgresql":
        connection.execute(
            text("SELECT set_config('fource.org_id', :org_id, true)"), {"org_id": str(org_id)}
        )


def _enforce_foreign_keys(dbapi_connection: Any, connection_record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def org_of(session: AsyncSession) -> uuid.UUID:
    """The organisation an organisation session is confined to; anything else is a bug."""
    org_id = session.info.get("org_id")
    if not isinstance(org_id, uuid.UUID):
        raise RuntimeError("This needs an organisation session (Database.org_session).")
    return org_id


# SQLite takes its write lock at a transaction's first write; this one touches no row.
_SQLITE_WRITE_LOCK = text("UPDATE orgs SET slug = slug WHERE 0")
_ADVISORY_LOCK = text("SELECT pg_advisory_xact_lock(:key)")
_LOCK_CONTEXT = b"4ce-org-lock-v1"


def _lock_key(org_id: uuid.UUID) -> int:
    """The organisation's key for PostgreSQL's advisory locks: signed 64 bits, the same in
    every process, and apart from any other use of advisory locks by its context."""
    digest = hashlib.sha256(_LOCK_CONTEXT + org_id.bytes).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


async def lock_org(session: AsyncSession) -> None:
    """Waits for, then holds, the organisation's lock until the session's transaction ends, so
    a check and the write it allows are one step across processes (setup's "no user yet" and
    its first admin). Take it first in the session, before reading what it guards.

    PostgreSQL: a transaction-scoped advisory lock keyed by the organisation, since the app
    role can't lock the organisation's row. SQLite: a write that touches no row, which takes
    the database's write lock now, where SQLite would otherwise take it at the first write,
    after the check; there one organisation's lock holds back every other writer too, and a
    call that waits gives up after the driver's busy timeout (5 seconds by default) with
    OperationalError."""
    org_id = org_of(session)
    connection = await session.connection()
    if connection.dialect.name == "postgresql":
        await session.execute(_ADVISORY_LOCK, {"key": _lock_key(org_id)})
    else:
        await session.execute(_SQLITE_WRITE_LOCK)


def table_missing(error: DBAPIError) -> bool:
    """Whether the database has no such table yet (it isn't migrated): SQLite words it,
    PostgreSQL gives state 42P01. Any other error, such as an unreachable database, is not."""
    original = error.orig
    return "no such table" in str(original) or getattr(original, "sqlstate", None) == "42P01"


def column_missing(error: DBAPIError) -> bool:
    """Whether a table lacks a column the code expects (a migration that adds it hasn't run):
    SQLite words it ("no such column" when reading, "has no column named" when inserting),
    PostgreSQL gives state 42703. Any other error is not."""
    message = str(error.orig)
    return (
        "no such column" in message
        or "has no column named" in message
        or getattr(error.orig, "sqlstate", None) == "42703"
    )


class Database:
    """One database: SQLite (the zero-setup default) or PostgreSQL 18 (production)."""

    def __init__(self, url: str) -> None:
        parsed = make_url(url)
        is_sqlite = parsed.get_backend_name() == "sqlite"
        if is_sqlite and parsed.database not in (None, "", ":memory:"):
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_async_engine(parsed)
        if is_sqlite:
            event.listen(self.engine.sync_engine, "connect", _enforce_foreign_keys)
        self._sessions = async_sessionmaker(
            self.engine, sync_session_class=ScopedSession, expire_on_commit=False
        )

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession]:
        """Unscoped: only for tables without an organisation (orgs) and set-up work."""
        async with self._sessions() as session:
            yield session

    @asynccontextmanager
    async def org_session(self, org_id: uuid.UUID) -> AsyncGenerator[AsyncSession]:
        """Everything read or written here belongs to one organisation. Commits on success."""
        async with self._sessions(info={"org_id": org_id}) as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    async def org_id(self, slug: str) -> uuid.UUID | None:
        async with self.session() as session:
            return await session.scalar(select(Org.id).where(Org.slug == slug))

    async def org_slug(self, org_id: uuid.UUID) -> str | None:
        async with self.session() as session:
            return await session.scalar(select(Org.slug).where(Org.id == org_id))

    async def ping(self) -> bool:
        try:
            async with self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except (SQLAlchemyError, OSError):
            return False
        return True

    async def dispose(self) -> None:
        await self.engine.dispose()
