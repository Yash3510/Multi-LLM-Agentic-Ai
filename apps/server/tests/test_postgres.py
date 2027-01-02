import asyncio
import importlib.util
import logging
import os
import secrets
import uuid
from collections.abc import AsyncIterator, Generator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from pydantic import SecretStr
from sqlalchemy import Connection, create_engine, select, text, update
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import Settings, new_id, now, set_clock
from fource.db import Database, lock_org
from fource.identity import InvalidEmail, Role, create_user, set_up, setup_code
from fource.jobs import (
    Handler,
    HeldJob,
    Job,
    Recurring,
    Worker,
    enqueue,
    listen_for_jobs,
    take,
)
from fource.knowledge import documents
from fource.ledger import EntryType, append, read_entries, verify_ledger
from fource.packs import PackChecks, PackVersion, install_pack, load_pack
from fource.server import cli
from fource.server.main import UnsafeDatabaseRole, create_app
from fource.server.migrate import downgrade, upgrade
from fource.server.worker import run_worker

pytestmark = [pytest.mark.postgres, pytest.mark.anyio]
SECRET = "s" * 40
PASSWORD = "correct horse battery"
PACK_TEST_DATA = Path(__file__).parents[3] / "core/packs/tests/fixtures"
_SPEC = importlib.util.spec_from_file_location("fake_checks", PACK_TEST_DATA / "fake_checks.py")
assert _SPEC is not None and _SPEC.loader is not None
fakes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fakes)


@contextmanager
def connect(url: str) -> Generator[Connection]:
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            yield connection
    finally:
        engine.dispose()


def set_org(connection: Connection, org_id: uuid.UUID) -> None:
    connection.execute(
        text("SELECT set_config('fource.org_id', :org, false)"), {"org": str(org_id)}
    )


def conninfo(url: str) -> str:
    """The URL's parts as libpq keyword/value text, which psycopg quotes itself. A URI rendered
    from the URL would need every character of the password escaped, and libpq refuses one
    with a space."""
    parts = make_url(url)
    given: dict[str, str | int | None] = {
        "host": parts.host,
        "port": parts.port,
        "user": parts.username,
        "password": parts.password,
        "dbname": parts.database,
    }
    return make_conninfo("", **{key: value for key, value in given.items() if value is not None})


def test_the_helpers_connect_with_a_password_that_has_spaces() -> None:
    # No database needed: the text the probes hand to psycopg must keep the password whole.
    url = URL.create(
        "postgresql+psycopg",
        username="fource",
        password="pa ss:w@rd",
        host="localhost",
        port=55432,
        database="fource_test_x",
    ).render_as_string(hide_password=False)
    parsed = conninfo_to_dict(conninfo(url))
    assert (parsed["password"], parsed["port"], parsed["dbname"]) == (
        "pa ss:w@rd",
        "55432",
        "fource_test_x",
    )


async def listener_pid(owner: str) -> int:
    """The backend of a job listener that is connected and idle, as the owner sees it. One async
    connection, so waiting never blocks the event loop the worker and listener run on."""
    database = make_url(owner).database

    async def look() -> int:
        async with await psycopg.AsyncConnection.connect(conninfo(owner), autocommit=True) as seen:
            while True:
                cursor = await seen.execute(
                    "SELECT pid FROM pg_stat_activity WHERE datname = %s"
                    " AND query = 'LISTEN fource_jobs' AND state = 'idle'",
                    (database,),
                )
                row = await cursor.fetchone()
                if row is not None:
                    return int(row[0])
                await asyncio.sleep(0.1)

    return await asyncio.wait_for(look(), 10)


async def app_role_is_idle(owner: str, app: str) -> None:
    """Returns once no backend of the app role is working: the job listener sits idle in LISTEN
    and a pooled connection is idle between passes. Seen twice in a row, so the gap between a
    wake-up's two passes does not count as rest."""
    database, role = make_url(owner).database, make_url(app).username

    async def look() -> None:
        async with await psycopg.AsyncConnection.connect(conninfo(owner), autocommit=True) as seen:
            # Another role's `state` is NULL to anyone else, which the count below would take
            # for idle: so a probe that cannot see it fails the test rather than pass it.
            cursor = await seen.execute(
                "SELECT rolsuper OR pg_has_role(current_user, 'pg_read_all_stats', 'MEMBER')"
                " FROM pg_roles WHERE rolname = current_user"
            )
            sees = await cursor.fetchone()
            if sees is None or not sees[0]:
                pytest.fail(
                    "The idle wait needs a probe that can see other roles' state: connect as a "
                    "superuser or a member of pg_read_all_stats."
                )
            quiet = 0
            while quiet < 2:
                cursor = await seen.execute(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE datname = %s AND usename = %s AND state <> 'idle'",
                    (database, role),
                )
                row = await cursor.fetchone()
                quiet = quiet + 1 if row is not None and row[0] == 0 else 0
                await asyncio.sleep(0.1)

    await asyncio.wait_for(look(), 10)


async def test_the_idle_wait_fails_when_the_probe_cannot_see_other_roles(
    postgres: tuple[str, str],
) -> None:
    # pg_stat_activity shows another role's `state` only to a superuser or a member of
    # pg_read_all_stats; for anyone else it is NULL, which must never count as idle. The app
    # role is such a role.
    _, app = postgres
    with pytest.raises(pytest.fail.Exception, match="pg_read_all_stats"):
        await app_role_is_idle(app, app)


@pytest.fixture
def orgs(postgres: tuple[str, str]) -> tuple[uuid.UUID, uuid.UUID]:
    """The migrated database with a second organisation. Sync on purpose: migrations run
    their own event loop."""
    owner, _ = postgres
    upgrade(owner)
    second = new_id()
    with connect(owner) as connection:
        first = connection.execute(text("SELECT id FROM orgs WHERE slug = 'default'")).scalar_one()
        connection.execute(
            text(
                "INSERT INTO orgs (id, slug, name, created_at)"
                " VALUES (:id, 'second', 'Second', :at)"
            ),
            {"id": second, "at": now().replace(tzinfo=None)},
        )
        connection.commit()
    return first, second


@pytest.fixture
async def users(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> tuple[uuid.UUID, uuid.UUID]:
    """One user in each organisation, created through the app role."""
    _, app = postgres
    database = Database(app)
    for org_id, email in zip(orgs, ("first@example.com", "second@example.com"), strict=True):
        async with database.org_session(org_id) as session:
            await create_user(session, email=email, password=PASSWORD, roles=[Role.VIEWER])
    await database.dispose()
    return orgs


def test_migrations_go_up_down_and_up_again_on_postgres(postgres: tuple[str, str]) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "base")
    upgrade(owner)
    with connect(owner) as connection:
        assert connection.execute(text("SELECT to_regclass('public.users')")).scalar() is not None


async def test_the_app_role_sees_nothing_without_an_organisation(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        assert connection.execute(text("SELECT count(*) FROM users")).scalar() == 0


async def test_raw_sql_sees_only_the_set_organisation(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        set_org(connection, users[0])
        emails = connection.execute(text("SELECT email FROM users")).scalars().all()
    assert emails == ["first@example.com"]


async def test_the_app_role_cannot_write_into_another_organisation(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        set_org(connection, users[0])
        with pytest.raises(DBAPIError, match="row-level security"):
            connection.execute(
                text("UPDATE users SET org_id = :other WHERE email = 'first@example.com'"),
                {"other": users[1]},
            )


async def test_the_app_role_cannot_turn_row_level_security_off(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        with pytest.raises(DBAPIError, match="owner"):
            connection.execute(text("ALTER TABLE users DISABLE ROW LEVEL SECURITY"))


@pytest.fixture
async def pg_client(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(postgres[1]))
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    await app.state.database.dispose()


async def test_sign_in_end_to_end_on_postgres(pg_client: httpx.AsyncClient) -> None:
    signed_in = await pg_client.post(
        "/api/auth/signin", json={"email": "first@example.com", "password": PASSWORD}
    )
    assert signed_in.status_code == 200
    assert (await pg_client.get("/api/auth/session")).json()["email"] == "first@example.com"


async def test_five_wrong_passwords_lock_the_account_on_postgres(
    pg_client: httpx.AsyncClient,
) -> None:
    for _ in range(5):
        wrong = await pg_client.post(
            "/api/auth/signin", json={"email": "first@example.com", "password": "wrong password!"}
        )
        assert wrong.status_code == 401
    locked = await pg_client.post(
        "/api/auth/signin", json={"email": "first@example.com", "password": PASSWORD}
    )
    assert (locked.status_code, locked.json()["error"]["code"]) == (423, "account_locked")


async def test_an_admin_sees_only_their_own_organisations_people_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID], pg_client: httpx.AsyncClient
) -> None:
    database = Database(postgres[1])
    async with database.org_session(users[0]) as session:
        await create_user(session, email="admin@example.com", password=PASSWORD, roles=[Role.ADMIN])
    await database.dispose()
    body = {"email": "admin@example.com", "password": PASSWORD}
    assert (await pg_client.post("/api/auth/signin", json=body)).status_code == 200
    people = (await pg_client.get("/api/admin/users")).json()
    assert [row["email"] for row in people] == ["admin@example.com", "first@example.com"]
    assert people[0]["last_signin_at"] is not None  # written through the app role


async def test_two_admins_taking_each_others_admin_role_take_turns_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID], pg_client: httpx.AsyncClient
) -> None:
    """Another transaction takes Bob's Admin role under the organisation lock and keeps the lock
    until Bob's own change, taking Ada's, waits on it; Bob is then no longer an Admin, so his
    change is refused and Ada stays one."""
    database = Database(postgres[1])

    async def a_lock_waits() -> bool:
        async with database.session() as session:
            waiting = text(
                "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted"
            )
            return (await session.execute(waiting)).scalar_one() > 0

    try:
        async with database.org_session(users[0]) as session:
            for email in ("ada@example.com", "bob@example.com"):
                await create_user(session, email=email, password=PASSWORD, roles=[Role.ADMIN])
        body = {"email": "bob@example.com", "password": PASSWORD}
        assert (await pg_client.post("/api/auth/signin", json=body)).status_code == 200
        listed = (await pg_client.get("/api/admin/users")).json()
        ada = next(row["id"] for row in listed if row["email"] == "ada@example.com")
        headers = {"X-CSRF-Token": pg_client.cookies["fource_csrf"]}
        async with database.org_session(users[0]) as holder:
            await lock_org(holder)
            bob_viewer = "UPDATE users SET roles = '[\"Viewer\"]' WHERE email = 'bob@example.com'"
            await holder.execute(text(bob_viewer))
            change = {"roles": ["Viewer"]}
            racing = asyncio.create_task(
                pg_client.patch(f"/api/admin/users/{ada}", json=change, headers=headers)
            )
            async with asyncio.timeout(10):
                while not racing.done() and not await a_lock_waits():
                    await asyncio.sleep(0.05)
        answer = await racing
        async with database.org_session(users[0]) as session:
            rows = (await session.execute(text("SELECT email, roles FROM users"))).all()
    finally:
        await database.dispose()
    roles = {email: held for email, held in rows}
    outcome = (answer.status_code, roles["ada@example.com"], roles["bob@example.com"])
    assert outcome == (403, ["Admin"], ["Viewer"])
    assert answer.json()["error"]["code"] == "forbidden"


async def test_a_role_change_answers_with_its_ledger_entrys_number_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID], pg_client: httpx.AsyncClient
) -> None:
    database = Database(postgres[1])
    try:
        async with database.org_session(users[0]) as session:
            await create_user(
                session, email="admin@example.com", password=PASSWORD, roles=[Role.ADMIN]
            )
        body = {"email": "admin@example.com", "password": PASSWORD}
        assert (await pg_client.post("/api/auth/signin", json=body)).status_code == 200
        listed = (await pg_client.get("/api/admin/users")).json()
        first = next(row["id"] for row in listed if row["email"] == "first@example.com")
        headers = {"X-CSRF-Token": pg_client.cookies["fource_csrf"]}
        url, change = f"/api/admin/users/{first}", {"roles": ["Reviewer"]}
        changed = await pg_client.patch(url, json=change, headers=headers)
        async with database.org_session(users[0]) as session:
            last = [entry async for entry in read_entries(session)][-1]
        repeated = await pg_client.patch(url, json=change, headers=headers)
    finally:
        await database.dispose()
    assert last.type == EntryType.CONFIG_CHANGE
    assert (changed.status_code, changed.json()["ledger"]) == (200, last.seq)
    assert (repeated.status_code, repeated.json()["ledger"]) == (200, None)


async def test_a_collection_is_created_and_listed_through_the_app_role_on_postgres(
    pg_client: httpx.AsyncClient,
) -> None:
    """The organisation's lock, the insert, the ledger entry and the grouped count all run as
    fource_app under row-level security."""
    body = {"email": "first@example.com", "password": PASSWORD}
    assert (await pg_client.post("/api/auth/signin", json=body)).status_code == 200
    headers = {"X-CSRF-Token": pg_client.cookies["fource_csrf"]}
    name = {"name": "Handbooks"}
    made = await pg_client.post("/api/collections", json=name, headers=headers)
    again = await pg_client.post("/api/collections", json=name, headers=headers)
    listed = (await pg_client.get("/api/collections")).json()["collections"]
    view = await pg_client.get(f"/api/collections/{made.json()['id']}")
    assert (made.status_code, again.status_code, view.status_code) == (201, 409, 200)
    assert listed == [made.json()] == [view.json()["collection"]]


async def test_the_worker_reads_an_upload_through_the_app_role_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID], tmp_path: Path
) -> None:
    """Ingest's own short sessions, the update that returns the row, the pages and the entry
    all run as fource_app under row-level security."""
    settings = Settings(
        secret_key=SecretStr(SECRET),
        database_url=SecretStr(postgres[1]),
        data_dir=tmp_path,
        knowledge_scanner="none",
    )
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        body = {"email": "first@example.com", "password": PASSWORD}
        assert (await client.post("/api/auth/signin", json=body)).status_code == 200
        headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
        name = {"name": "Handbooks"}
        made = await client.post("/api/collections", json=name, headers=headers)
        collection = f"/api/collections/{made.json()['id']}"
        path = f"{collection}/documents?name=notes.txt"
        await client.post(path, content=b"Line 3.", headers=headers)
        assert await run_worker(settings, once=True) == 0
        view = (await client.get(collection)).json()
    await app.state.database.dispose()
    assert [each["state"] for each in view["documents"]] == ["parsed"]
    assert (view["collection"]["documents"], view["collection"]["ingesting"]) == (1, 0)


async def test_a_racing_upload_is_answered_as_a_duplicate_on_postgres(
    postgres: tuple[str, str],
    users: tuple[uuid.UUID, uuid.UUID],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The index refuses the row as fource_app. The savepoint has to keep the transaction and
    its organisation, or the new file couldn't be deleted and the winner read."""
    url = SecretStr(postgres[1])
    app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=url, data_dir=tmp_path))
    look, looks = documents.live_document, list[str]()

    async def missing_the_third_time(
        session: AsyncSession, collection_id: uuid.UUID, sha256: str
    ) -> object:
        looks.append(sha256)
        return None if len(looks) == 3 else await look(session, collection_id, sha256)

    monkeypatch.setattr(documents, "live_document", missing_the_third_time)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        body = {"email": "first@example.com", "password": PASSWORD}
        assert (await client.post("/api/auth/signin", json=body)).status_code == 200
        headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
        name = {"name": "Handbooks"}
        made = await client.post("/api/collections", json=name, headers=headers)
        collection = f"/api/collections/{made.json()['id']}"
        path = f"{collection}/documents?name=notes.txt"
        answers = [await client.post(path, content=b"Line 3.", headers=headers) for _ in range(3)]
        view = (await client.get(collection)).json()
    await app.state.database.dispose()
    assert [answer.status_code for answer in answers] == [201, 200, 200]
    assert len(looks) == 4  # the third upload looked again after the refusal
    assert view["documents"] == [answers[0].json()["document"]]


@pytest.mark.parametrize(
    "email", ["a\x00@example.com", "e" * 320 + "@example.com"], ids=["nul", "too-long"]
)
async def test_unstorable_emails_raise_the_domain_error_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID], email: str
) -> None:
    database = Database(postgres[1])
    try:
        async with database.org_session(orgs[0]) as session:
            with pytest.raises(InvalidEmail):
                await create_user(session, email=email, password=PASSWORD, roles=[])
    finally:
        await database.dispose()


async def test_the_server_refuses_to_start_as_a_role_that_bypasses_row_level_security(
    postgres: tuple[str, str],
) -> None:
    owner = postgres[0]
    app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(owner)))
    with pytest.raises(UnsafeDatabaseRole) as refused:
        async with app.router.lifespan_context(app):
            pass
    url = make_url(owner)
    message = refused.value.message
    assert f"'{url.username}'" in message and "fource_app" in message
    assert url.password is not None and url.password not in message


async def test_the_server_refuses_to_start_as_a_non_superuser_role_with_bypassrls(
    postgres: tuple[str, str],
) -> None:
    # The owner above is a superuser; this role is not, so only BYPASSRLS can make it unsafe.
    # Roles belong to the cluster, so dropping the test database would not remove it. (Any role
    # may connect to a new database, so it needs no grant.)
    owner = make_url(postgres[0])
    role = f"fource_test_bypass_{uuid.uuid4().hex[:12]}"
    password = secrets.token_hex(16)
    admin = create_engine(owner, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {role} LOGIN NOSUPERUSER BYPASSRLS PASSWORD '{password}'"
            )
        url = owner.set(username=role, password=password).render_as_string(hide_password=False)
        app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(url)))
        with pytest.raises(UnsafeDatabaseRole) as refused:
            async with app.router.lifespan_context(app):
                pass
    finally:
        with admin.connect() as connection:
            connection.exec_driver_sql(f"DROP ROLE IF EXISTS {role}")
        admin.dispose()
    message = refused.value.message
    assert f"'{role}'" in message and "fource_app" in message
    assert password not in message


async def test_the_server_refuses_to_start_as_the_owner_of_the_ledger_tables(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    # On managed PostgreSQL the owner is often not a superuser. As owner it could still switch
    # the ledger's trigger off or remove its forced row-level security, so it is refused too.
    # Roles belong to the cluster, so the role is dropped in the end, and the table goes back to
    # its owner first (a role that owns something can't be dropped).
    owner = make_url(postgres[0])
    assert owner.username is not None
    role = f"fource_test_owner_{uuid.uuid4().hex[:12]}"
    password = secrets.token_hex(16)
    admin = create_engine(owner, isolation_level="AUTOCOMMIT")
    created = handed_over = False
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {role} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{password}'"
            )
            created = True
            connection.exec_driver_sql(f"GRANT CREATE ON SCHEMA public TO {role}")
            connection.exec_driver_sql(f"ALTER TABLE ledger_entries OWNER TO {role}")
            handed_over = True
        url = owner.set(username=role, password=password).render_as_string(hide_password=False)
        app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(url)))
        with pytest.raises(UnsafeDatabaseRole) as refused:
            async with app.router.lifespan_context(app):
                pass
    finally:
        with admin.connect() as connection:
            if handed_over:
                connection.exec_driver_sql(
                    f'ALTER TABLE ledger_entries OWNER TO "{owner.username}"'
                )
            if created:
                connection.exec_driver_sql(f"REVOKE CREATE ON SCHEMA public FROM {role}")
                connection.exec_driver_sql(f"DROP ROLE {role}")
        admin.dispose()
    message = refused.value.message
    assert f"'{role}'" in message and "owns tables under row-level security" in message
    assert password not in message


async def test_the_server_refuses_to_start_as_a_noinherit_member_of_the_owner(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    # NOINHERIT: the role holds none of the owner's privileges until it runs SET ROLE, which it
    # may do at any time, so pg_has_role(..., 'USAGE') says no while 'MEMBER' says yes. Roles
    # belong to the cluster, so the role is dropped in the end (its membership goes with it).
    owner = make_url(postgres[0])
    assert owner.username is not None
    role = f"fource_test_member_{uuid.uuid4().hex[:12]}"
    password = secrets.token_hex(16)
    admin = create_engine(owner, isolation_level="AUTOCOMMIT")
    created = False
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {role} LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS PASSWORD '{password}'"
            )
            created = True
            connection.exec_driver_sql(f'GRANT "{owner.username}" TO {role}')
        url = owner.set(username=role, password=password).render_as_string(hide_password=False)
        app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(url)))
        with pytest.raises(UnsafeDatabaseRole) as refused:
            async with app.router.lifespan_context(app):
                pass
    finally:
        with admin.connect() as connection:
            if created:
                connection.exec_driver_sql(f"DROP ROLE {role}")
        admin.dispose()
    message = refused.value.message
    assert f"'{role}'" in message and "member of a role that does" in message
    assert password not in message


async def test_the_server_refuses_to_start_as_the_owner_of_any_table_under_row_level_security(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    # Not only the ledger's owner: whoever owns users could remove that table's forced
    # row-level security. The table goes back to its owner before the role is dropped.
    owner = make_url(postgres[0])
    assert owner.username is not None
    role = f"fource_test_owner_{uuid.uuid4().hex[:12]}"
    password = secrets.token_hex(16)
    admin = create_engine(owner, isolation_level="AUTOCOMMIT")
    created = handed_over = False
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(
                f"CREATE ROLE {role} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{password}'"
            )
            created = True
            connection.exec_driver_sql(f"GRANT CREATE ON SCHEMA public TO {role}")
            connection.exec_driver_sql(f"ALTER TABLE users OWNER TO {role}")
            handed_over = True
        url = owner.set(username=role, password=password).render_as_string(hide_password=False)
        app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(url)))
        with pytest.raises(UnsafeDatabaseRole) as refused:
            async with app.router.lifespan_context(app):
                pass
    finally:
        with admin.connect() as connection:
            if handed_over:
                connection.exec_driver_sql(f'ALTER TABLE users OWNER TO "{owner.username}"')
            if created:
                connection.exec_driver_sql(f"REVOKE CREATE ON SCHEMA public FROM {role}")
                connection.exec_driver_sql(f"DROP ROLE {role}")
        admin.dispose()
    message = refused.value.message
    assert f"'{role}'" in message and "owns tables under row-level security" in message
    assert password not in message


async def test_the_server_starts_and_stops_as_the_app_role(postgres: tuple[str, str]) -> None:
    app = create_app(Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(postgres[1])))
    async with app.router.lifespan_context(app):
        assert await app.state.database.ping()


@pytest.fixture
def worker_env(
    postgres: tuple[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[str, str]:
    """A migrated database, a throwaway signing key and scheduled checkpoints on, for the
    worker command. Sync on purpose: the CLI runs its own event loop."""
    owner, app = postgres
    upgrade(owner)
    monkeypatch.chdir(tmp_path)  # no .env from the repository, and data/ lands here
    for name in [n for n in os.environ if n.startswith("FOURCE_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("FOURCE_SECRET_KEY", SECRET)
    monkeypatch.setenv("FOURCE_LEDGER_CHECKPOINT_MINUTES", "60")
    monkeypatch.setenv("FOURCE_DATABASE_URL", owner)
    assert cli.main(["ledger", "keygen"]) == 0
    return owner, app


def test_the_worker_refuses_to_run_as_the_owner(
    worker_env: tuple[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    # The same role check as the server's, before the worker takes any job: as the owner it
    # would run jobs in every organisation with row-level security off.
    owner, _ = worker_env
    capsys.readouterr()
    assert cli.main(["worker", "--once"]) == 1
    out = capsys.readouterr().out
    password = make_url(owner).password
    assert "fource_app" in out and password is not None and password not in out
    with connect(owner) as connection:
        assert connection.execute(text("SELECT count(*) FROM jobs")).scalar() == 0


def test_the_worker_signs_a_checkpoint_as_the_app_role(
    worker_env: tuple[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Jobs run under row-level security: the scheduled checkpoint reads the ledger of the one
    # organisation it was enqueued for.
    _, app = worker_env
    monkeypatch.setenv("FOURCE_DATABASE_URL", app)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": PASSWORD)
    assert cli.main(["create-user", "ada@example.com", "--role", "Viewer"]) == 0
    capsys.readouterr()
    assert cli.main(["worker", "--once"]) == 0
    assert "Ran 1 job attempt." in capsys.readouterr().out
    saved = tmp_path / "data" / "ledger" / "checkpoints"
    assert [file.name for file in saved.iterdir()] == ["default-0000000001.json"]


def test_approve_user_changes_roles_as_the_app_role(
    worker_env: tuple[str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The command line's role change runs under row-level security and takes the organisation
    # lock, as the people list's does; the worker's fixture gives a migrated database.
    owner, app = worker_env
    monkeypatch.setenv("FOURCE_DATABASE_URL", app)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": PASSWORD)
    assert cli.main(["create-user", "ada@example.com", "--role", "Admin"]) == 0
    assert cli.main(["create-user", "grace@example.com", "--role", "Viewer"]) == 0
    capsys.readouterr()
    assert cli.main(["approve-user", "grace@example.com", "--role", "Author"]) == 0
    assert cli.main(["approve-user", "ada@example.com", "--role", "Viewer"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "grace@example.com now has the roles Author.",
        "That would leave no active Admin. Make someone else an Admin first.",
    ]
    with connect(owner) as connection:
        rows = connection.execute(text("SELECT email, roles FROM users ORDER BY email")).all()
    assert [tuple(row) for row in rows] == [
        ("ada@example.com", ["Admin"]),
        ("grace@example.com", ["Author"]),
    ]


LEDGER_CHANGES = (
    "UPDATE ledger_entries SET actor = 'anonymous'",
    "DELETE FROM ledger_entries",
    "TRUNCATE ledger_entries",
)


async def test_the_app_role_may_only_add_and_read_ledger_entries(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        for statement in LEDGER_CHANGES:
            set_org(connection, users[0])  # again: the rollback below undoes it
            with pytest.raises(DBAPIError, match="permission denied"):
                connection.execute(text(statement))
            connection.rollback()
        set_org(connection, users[0])
        # The INSERT grant: one entry for its own organisation (a checkpoint-shaped row; the
        # chain's validity is not what is tested here).
        connection.execute(
            text(
                "INSERT INTO ledger_entries (id, org_id, created_at, seq, at, type, actor,"
                " refs, prev, hash) VALUES (:id, :org, now(), 99, now(), 'checkpoint',"
                " 'system', '{}', :zero, :zero)"
            ),
            {"id": new_id(), "org": users[0], "zero": "0" * 64},
        )
        assert connection.execute(text("SELECT count(*) FROM ledger_entries")).scalar() == 2


async def test_the_app_role_cannot_delete_a_ledger_head(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        set_org(connection, users[0])
        with pytest.raises(DBAPIError, match="permission denied"):
            connection.execute(text("DELETE FROM ledger_heads"))


async def test_even_the_owner_cannot_change_or_empty_the_ledger(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    # The owner is the bundled image's superuser, so row-level security does not apply to it;
    # the trigger refuses it regardless. (Setting the organisation keeps the test true for an
    # owner that is not a superuser, whose forced policy would otherwise hide every row.)
    with connect(postgres[0]) as connection:
        for statement in LEDGER_CHANGES:
            set_org(connection, users[0])  # again: the rollback below undoes it
            with pytest.raises(DBAPIError, match="insert-only"):
                connection.execute(text(statement))
            connection.rollback()


@pytest.mark.parametrize("table", ["ledger_entries", "ledger_heads"])
async def test_row_level_security_is_enabled_and_forced_on_the_ledger(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID], table: str
) -> None:
    with connect(postgres[0]) as connection:
        flags = connection.execute(
            text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = :t"),
            {"t": table},
        ).one()
    assert tuple(flags) == (True, True)


async def test_each_organisation_reads_only_its_own_ledger_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        set_org(connection, users[1])
        owners = connection.execute(text("SELECT org_id FROM ledger_entries")).scalars().all()
        heads = connection.execute(text("SELECT org_id FROM ledger_heads")).scalars().all()
    assert owners == [users[1]]
    assert heads == [users[1]]


async def test_the_app_role_cannot_add_an_entry_to_another_organisations_ledger(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    with connect(postgres[1]) as connection:
        set_org(connection, users[0])
        with pytest.raises(DBAPIError, match="row-level security"):
            connection.execute(
                text(
                    "INSERT INTO ledger_entries (id, org_id, created_at, seq, at, type, actor,"
                    " refs, prev, hash) VALUES (:id, :org, now(), 99, now(), 'checkpoint',"
                    " 'system', '{}', :zero, :zero)"
                ),
                {"id": new_id(), "org": users[1], "zero": "0" * 64},
            )


async def test_concurrent_writers_keep_the_chain_whole_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])

    async def write() -> None:
        async with database.org_session(users[0]) as session:
            await append(session, EntryType.SIGNOUT, actor="system")

    try:
        await asyncio.gather(*(write() for _ in range(20)))
        async with database.org_session(users[0]) as session:
            result = await verify_ledger(session)
    finally:
        await database.dispose()
    assert result.ok and (result.entries, result.head_seq) == (21, 21)


async def test_concurrent_first_writers_of_an_empty_ledger_take_one_to_twenty(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    """The head row doesn't exist yet: every writer races to create it, then to bump it."""
    database = Database(postgres[1])

    async def write() -> None:
        async with database.org_session(orgs[1]) as session:
            await append(session, EntryType.SIGNOUT, actor="system")

    try:
        await asyncio.gather(*(write() for _ in range(20)))
        async with database.org_session(orgs[1]) as session:
            seqs = [entry.seq async for entry in read_entries(session)]
            result = await verify_ledger(session)
    finally:
        await database.dispose()
    assert seqs == list(range(1, 21))
    assert result.ok and (result.entries, result.head_seq) == (20, 20)


async def test_a_deeply_nested_refs_cell_fails_verification_cleanly_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    """On CPython 3.12 the driver decodes this 2000-deep value, so verification reports the
    entry as "altered" (its refs are not an object). The "unreadable" path, where the driver
    raises RecursionError while fetching (fource.ledger.store.read_entries), is not reached
    here: the stubbed tests in core/ledger/tests/test_store.py cover it. Either kind passes, so
    an interpreter that fails to decode the value is accepted too."""
    deep = "[" * 2000 + "]" * 2000
    with connect(postgres[0]) as connection:
        # Only the owner may switch the trigger off, which is how a tampered cell gets in.
        set_org(connection, users[0])
        connection.execute(
            text("ALTER TABLE ledger_entries DISABLE TRIGGER ledger_entries_insert_only")
        )
        connection.execute(
            text("UPDATE ledger_entries SET refs = CAST(:deep AS json) WHERE org_id = :org"),
            {"deep": deep, "org": users[0]},
        )
        connection.execute(
            text("ALTER TABLE ledger_entries ENABLE TRIGGER ledger_entries_insert_only")
        )
        connection.commit()
        stored = connection.execute(
            text("SELECT length(CAST(refs AS text)) FROM ledger_entries WHERE org_id = :org"),
            {"org": users[0]},
        ).scalar_one()
    assert stored == len(deep)  # the deep value really is in the database
    database = Database(postgres[1])
    try:
        async with database.org_session(users[0]) as session:
            result = await verify_ledger(session)
    finally:
        await database.dispose()
    assert not result.ok
    assert {problem.kind for problem in result.problems} & {"altered", "unreadable"}


async def test_each_organisation_sees_only_its_own_jobs_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])
    try:
        for org_id in orgs:
            async with database.org_session(org_id) as session:
                await enqueue(session, "test.work", {"for": str(org_id)})
    finally:
        await database.dispose()
    with connect(postgres[1]) as connection:
        set_org(connection, orgs[1])
        owners = connection.execute(text("SELECT org_id FROM jobs")).scalars().all()
    assert owners == [orgs[1]]


async def test_the_app_role_cannot_add_or_change_another_organisations_jobs(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])
    try:
        async with database.org_session(orgs[1]) as session:
            await enqueue(session, "test.work")
    finally:
        await database.dispose()
    with connect(postgres[1]) as connection:
        set_org(connection, orgs[0])
        with pytest.raises(DBAPIError, match="row-level security"):
            connection.execute(
                text(
                    "INSERT INTO jobs (id, org_id, created_at, kind, payload, state, run_at,"
                    " attempts, max_attempts) VALUES (:id, :org, now(), 'test.work', '{}',"
                    " 'queued', now(), 0, 5)"
                ),
                {"id": new_id(), "org": orgs[1]},
            )
        connection.rollback()
        changed = connection.execute(
            text("UPDATE jobs SET state = 'failed' WHERE org_id = :org"), {"org": orgs[1]}
        )
        assert changed.rowcount == 0  # the other organisation's job is not even visible
        connection.rollback()
    with connect(postgres[1]) as connection:
        set_org(connection, orgs[1])
        states = connection.execute(text("SELECT state FROM jobs")).scalars().all()
    assert states == ["queued"]


async def test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres(
    postgres: tuple[str, str],
    orgs: tuple[uuid.UUID, uuid.UUID],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    ran: list[uuid.UUID] = []

    async def note(session: AsyncSession, job: HeldJob) -> None:
        ran.append(job.org_id)

    hourly = Recurring("test.work", every=timedelta(hours=1))
    database = Database(postgres[1])
    try:
        workers = [Worker(database, {"test.work": Handler(note)}, recurring=[hourly]) for _ in "ab"]
        await asyncio.gather(*(worker.run_once() for worker in workers))
    finally:
        await database.dispose()
    assert sorted(ran) == sorted(orgs)  # each organisation's occurrence ran exactly once
    # The loser of the race must leave quietly: a failed step (an IntegrityError) is a warning.
    assert "failed" not in caplog.text
    with connect(postgres[1]) as connection:
        for org_id in orgs:
            set_org(connection, org_id)
            states = connection.execute(text("SELECT state FROM jobs ORDER BY state")).scalars()
            assert list(states) == ["done"]  # no second occurrence for this interval


class HandClock:
    """The time every 4CE package reads (fource.common.now), moved by hand."""

    def __init__(self) -> None:
        self.current = datetime(2026, 11, 14, 10, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.current


async def test_two_workers_after_downtime_run_a_recurring_job_once_on_postgres(
    postgres: tuple[str, str],
    orgs: tuple[uuid.UUID, uuid.UUID],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Worker B runs the due occurrence between worker A's look and A's insert. A's insert then
    succeeds (B's job is finished, so the key's index no longer blocks it) and only A's second
    look at the finished jobs, under READ COMMITTED, tells it that interval is taken."""
    clock = HandClock()
    set_clock(clock)
    database = Database(postgres[1])
    ran: list[uuid.UUID] = []

    async def note(session: AsyncSession, job: HeldJob) -> None:
        ran.append(job.org_id)

    hourly = Recurring("test.work", every=timedelta(hours=1))
    handlers = {"test.work": Handler(note)}
    worker_a = Worker(database, handlers, recurring=[hourly])
    worker_b = Worker(database, handlers, recurring=[hourly])
    real_enqueue = enqueue
    interleaved = False

    async def enqueue_after_the_other_worker(
        session: AsyncSession, *args: Any, **options: Any
    ) -> uuid.UUID:
        nonlocal interleaved
        if not interleaved:
            interleaved = True
            assert await worker_b.run_once() == 2
        return await real_enqueue(session, *args, **options)

    try:
        assert await worker_a.run_once() == 2  # 10:00 in both organisations
        clock.current += timedelta(hours=2)  # downtime longer than the interval
        monkeypatch.setattr("fource.jobs.worker.enqueue", enqueue_after_the_other_worker)
        await worker_a.run_once()
        assert interleaved
        states: dict[uuid.UUID, list[str]] = {}
        for org_id in orgs:
            async with database.org_session(org_id) as session:
                rows = await session.scalars(select(Job.state).order_by(Job.run_at, Job.id))
                states[org_id] = list(rows)
    finally:
        set_clock(None)
        await database.dispose()
    # The organisation A was in when B ran: 10:00 and 12:00, not 12:00 twice. The other one: A
    # looked after B, so it queued 13:00.
    assert sorted(states.values()) == [["done", "done"], ["done", "done", "queued"]]
    assert len(ran) == 4  # two organisations, two intervals


async def test_a_key_keeps_one_unfinished_job_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])
    try:
        ids: list[uuid.UUID] = []
        for _ in range(2):
            async with database.org_session(orgs[0]) as session:
                ids.append(await enqueue(session, "test.work", key="document:d-1"))
    finally:
        await database.dispose()
    assert ids[0] == ids[1]


async def test_takers_take_each_job_once_with_skip_locked(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])

    async def taker() -> list[uuid.UUID]:
        taken: list[uuid.UUID] = []
        while True:
            async with database.org_session(orgs[0]) as session:
                job = await take(session, ["test.work"], lease=timedelta(minutes=5))
            if job is None:
                return taken
            taken.append(job.id)

    try:
        expected: set[uuid.UUID] = set()
        for _ in range(20):
            async with database.org_session(orgs[0]) as session:
                expected.add(await enqueue(session, "test.work"))
        results = await asyncio.gather(*(taker() for _ in range(5)))
    finally:
        await database.dispose()
    every = [job_id for taken in results for job_id in taken]
    assert len(every) == 20 and set(every) == expected


async def test_a_taker_skips_a_job_whose_row_another_transaction_holds(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    """Without SKIP LOCKED the taker would wait for the held row; it must go on to the next."""
    database = Database(postgres[1])
    try:
        async with database.org_session(orgs[0]) as session:
            first = await enqueue(session, "test.work", run_at=now() - timedelta(minutes=2))
            second = await enqueue(session, "test.work", run_at=now() - timedelta(minutes=1))
        with connect(postgres[1]) as connection:
            set_org(connection, orgs[0])
            connection.execute(text("SELECT id FROM jobs WHERE id = :id FOR UPDATE"), {"id": first})
            try:  # the transaction stays open, holding the first job's row
                async with database.org_session(orgs[0]) as session:
                    job = await asyncio.wait_for(
                        take(session, ["test.work"], lease=timedelta(minutes=5)), 5
                    )
            finally:
                connection.rollback()
    finally:
        await database.dispose()
    assert job is not None and job.id == second


async def test_a_worker_runs_each_organisations_jobs_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    ran: list[uuid.UUID] = []

    async def note(session: AsyncSession, job: HeldJob) -> None:
        ran.append(job.org_id)

    database = Database(postgres[1])
    try:
        for org_id in orgs:
            async with database.org_session(org_id) as session:
                await enqueue(session, "test.work")
        assert await Worker(database, {"test.work": Handler(note)}).run_once() == 2
    finally:
        await database.dispose()
    assert sorted(ran) == sorted(orgs)


async def test_a_queued_job_wakes_a_listening_worker(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    woken, stop = asyncio.Event(), asyncio.Event()
    listener = asyncio.create_task(listen_for_jobs(postgres[1], woken.set, stop))
    database = Database(postgres[1])
    try:
        await asyncio.wait_for(woken.wait(), 10)  # it wakes once when it starts listening
        woken.clear()
        async with database.org_session(orgs[0]) as session:
            await enqueue(session, "test.work")
        await asyncio.wait_for(woken.wait(), 10)  # the NOTIFY sent at the commit
    finally:
        stop.set()
        await asyncio.wait_for(listener, 10)
        await database.dispose()


async def test_a_running_worker_is_woken_and_records_a_failed_attempt_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    async def work(session: AsyncSession, job: HeldJob) -> None:
        if job.payload.get("fail"):
            raise ValueError("a line quoted from a document")

    database = Database(postgres[1])
    worker = Worker(database, {"test.work": Handler(work)}, poll_seconds=60)
    running = asyncio.create_task(worker.run())
    try:
        # Queue nothing before the listener is live and the worker is at rest (its start-up
        # passes are over), so that only a NOTIFY can bring the outcomes in under the 60 s poll.
        # (A slow machine only makes the wait longer.)
        await listener_pid(postgres[0])
        await app_role_is_idle(*postgres)
        async with database.org_session(orgs[0]) as session:
            good = await enqueue(session, "test.work")
        async with database.org_session(orgs[0]) as session:
            bad = await enqueue(session, "test.work", {"fail": True})

        async def outcome() -> dict[uuid.UUID, tuple[str, int, str | None]]:
            while True:  # only a wake-up gets here before the 60 s poll
                async with database.org_session(orgs[0]) as session:
                    rows = (await session.scalars(select(Job))).all()
                seen = {row.id: (row.state, row.attempts, row.last_error) for row in rows}
                if seen[good][0] == "done" and seen[bad][1] == 1 and seen[bad][0] == "queued":
                    return seen
                await asyncio.sleep(0.1)

        seen = await asyncio.wait_for(outcome(), 10)
    finally:
        worker.stop()
        await asyncio.wait_for(running, 10)
        await database.dispose()
    assert seen[good][0] == "done"
    assert seen[bad] == ("queued", 1, "ValueError")


def test_the_jobs_table_is_under_forced_row_level_security(postgres: tuple[str, str]) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "0004")
    upgrade(owner)
    with connect(owner) as connection:
        flags = connection.execute(
            text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = 'jobs'")
        ).one()
    assert tuple(flags) == (True, True)


async def test_a_notification_carries_no_organisation_id(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    # NOTIFY is per database and row-level security does not apply to it: any session of the
    # app role may LISTEN, with no organisation set, and would see who is active.
    _, app = postgres
    database = Database(app)
    try:
        async with await psycopg.AsyncConnection.connect(
            conninfo(app), autocommit=True
        ) as listener:
            await listener.execute("LISTEN fource_jobs")
            async with database.org_session(orgs[1]) as session:
                await enqueue(session, "test.work")
            received = [note async for note in listener.notifies(timeout=10, stop_after=1)]
    finally:
        await database.dispose()
    assert [(note.channel, note.payload) for note in received] == [("fource_jobs", "")]


async def test_the_listener_connects_again_after_its_backend_is_terminated(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    owner, app = postgres
    wakes: list[bool] = []
    first, second = asyncio.Event(), asyncio.Event()

    def on_wake() -> None:
        wakes.append(True)
        (first if len(wakes) == 1 else second).set()

    stop = asyncio.Event()
    listener = asyncio.create_task(listen_for_jobs(app, on_wake, stop, retry_seconds=0.2))
    try:
        await asyncio.wait_for(first.wait(), 10)  # listening
        pid = await listener_pid(owner)
        with connect(owner) as connection:
            connection.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
        await asyncio.wait_for(second.wait(), 10)  # it listens again and wakes once more
        assert not listener.done()
    finally:
        stop.set()
        await asyncio.wait_for(listener, 10)


def test_stored_files_are_under_forced_row_level_security_without_delete(
    postgres: tuple[str, str],
) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "0005")
    upgrade(owner)
    with connect(owner) as connection:
        flags = connection.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                " WHERE relname = 'stored_files'"
            )
        ).one()
        granted = connection.execute(
            text(
                "SELECT privilege_type FROM information_schema.role_table_grants"
                " WHERE table_name = 'stored_files' AND grantee = 'fource_app'"
            )
        ).scalars()
        privileges = set(granted)
    assert tuple(flags) == (True, True)
    assert privileges == {"SELECT", "INSERT", "UPDATE"}  # a record outlives its bytes


async def test_the_app_role_cannot_reach_or_delete_another_organisations_files(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    insert = text(
        "INSERT INTO stored_files (id, org_id, created_at, name, content_type, size, sha256,"
        " created_by) VALUES (:id, :org, now(), 'a.txt', 'text/plain', 1, :sha, 'system')"
    )
    with connect(postgres[1]) as connection:
        set_org(connection, orgs[1])
        connection.execute(insert, {"id": new_id(), "org": orgs[1], "sha": "0" * 64})
        connection.commit()
        with pytest.raises(DBAPIError, match="permission denied"):
            connection.execute(text("DELETE FROM stored_files"))
        connection.rollback()
        set_org(connection, orgs[0])
        assert connection.execute(text("SELECT count(*) FROM stored_files")).scalar() == 0
        with pytest.raises(DBAPIError, match="row-level security"):
            connection.execute(insert, {"id": new_id(), "org": orgs[1], "sha": "0" * 64})
        connection.rollback()
        set_org(connection, orgs[0])  # again: the rollback above undid it
        changed = connection.execute(
            text("UPDATE stored_files SET deleted_by = 'system' WHERE org_id = :org"),
            {"org": orgs[1]},
        )
        assert changed.rowcount == 0  # the other organisation's record is not even visible
        connection.rollback()


def test_org_settings_are_under_forced_row_level_security_without_delete(
    postgres: tuple[str, str],
) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "0008")
    upgrade(owner)
    with connect(owner) as connection:
        flags = connection.execute(
            text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                " WHERE relname = 'org_settings'"
            )
        ).one()
        granted = connection.execute(
            text(
                "SELECT privilege_type FROM information_schema.role_table_grants"
                " WHERE table_name = 'org_settings' AND grantee = 'fource_app'"
            )
        ).scalars()
        privileges = set(granted)
    assert tuple(flags) == (True, True)
    assert privileges == {"SELECT", "INSERT", "UPDATE"}  # a setting changes; its row stays


async def test_the_app_role_cannot_reach_another_organisations_settings(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    insert = text(
        "INSERT INTO org_settings (id, org_id, created_at, signup) VALUES (:id, :org, now(), 'off')"
    )
    with connect(postgres[1]) as connection:
        set_org(connection, orgs[1])
        connection.execute(insert, {"id": new_id(), "org": orgs[1]})
        connection.commit()
        with pytest.raises(DBAPIError, match="permission denied"):
            connection.execute(text("DELETE FROM org_settings"))
        connection.rollback()
        set_org(connection, orgs[0])
        assert connection.execute(text("SELECT count(*) FROM org_settings")).scalar() == 0
        with pytest.raises(DBAPIError, match="row-level security"):
            connection.execute(insert, {"id": new_id(), "org": orgs[1]})
        connection.rollback()
        set_org(connection, orgs[0])  # again: the rollback above undid it
        changed = connection.execute(
            text("UPDATE org_settings SET signup = 'approval' WHERE org_id = :org"),
            {"org": orgs[1]},
        )
        assert changed.rowcount == 0  # the other organisation's settings are not even visible
        connection.rollback()


def test_the_knowledge_tables_are_under_forced_row_level_security(
    postgres: tuple[str, str],
) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "0010")
    upgrade(owner)
    kept = {"SELECT", "INSERT", "UPDATE"}  # ledger entries name these rows
    with connect(owner) as connection:
        for table, expected in (
            ("collections", kept),
            ("documents", kept),
            ("document_pages", kept | {"DELETE"}),
        ):
            flags = connection.execute(
                text(
                    "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                    " WHERE relname = :table"
                ),
                {"table": table},
            ).one()
            granted = connection.execute(
                text(
                    "SELECT privilege_type FROM information_schema.role_table_grants"
                    " WHERE table_name = :table AND grantee = 'fource_app'"
                ),
                {"table": table},
            ).scalars()
            assert (tuple(flags), set(granted)) == ((True, True), expected), table


async def test_the_app_role_cannot_reach_another_organisations_knowledge(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID]
) -> None:
    collection = text(
        "INSERT INTO collections (id, org_id, created_at, name, description, owner_id,"
        " classification) VALUES (:id, :org, now(), :name, '', :user, 'INTERNAL')"
    )
    stored = text(
        "INSERT INTO stored_files (id, org_id, created_at, name, content_type, size, sha256,"
        " created_by) VALUES (:file, :org, now(), 'a.txt', 'text/plain', 1, :sha, 'system')"
    )
    document = text(
        "INSERT INTO documents (id, org_id, created_at, collection_id, file_id, kind, sha256,"
        " state, added_by) VALUES (:id, :org, now(), :collection, :file, 'txt', :sha,"
        " 'scanning', :user)"
    )
    page = text(
        "INSERT INTO document_pages (id, org_id, created_at, document_id, number, width,"
        " height, source, text, blocks) VALUES (:id, :org, now(), :document, 1, 595, 842,"
        " 'text', '', '[]')"
    )
    with connect(postgres[1]) as connection:
        set_org(connection, users[1])
        user = connection.execute(text("SELECT id FROM users")).scalar_one()
        theirs = {"org": users[1], "user": user, "sha": "0" * 64, "file": new_id()}
        collection_id, document_id = new_id(), new_id()
        connection.execute(collection, theirs | {"id": collection_id, "name": "Manuals"})
        connection.execute(stored, theirs)
        theirs["collection"] = collection_id
        connection.execute(document, theirs | {"id": document_id})
        connection.execute(page, theirs | {"id": new_id(), "document": document_id})
        connection.commit()

        set_org(connection, users[1])
        with pytest.raises(DBAPIError, match="documents_live_content"):
            connection.execute(document, theirs | {"id": new_id()})
        connection.rollback()
        for table in ("documents", "collections"):
            set_org(connection, users[1])
            with pytest.raises(DBAPIError, match="permission denied"):
                connection.execute(text(f"DELETE FROM {table}"))
            connection.rollback()

        set_org(connection, users[0])
        for table in ("collections", "documents", "document_pages"):
            count = connection.execute(text(f"SELECT count(*) FROM {table}")).scalar()
            assert count == 0, table
        assert connection.execute(text("DELETE FROM document_pages")).rowcount == 0
        connection.rollback()
        for insert, values in (
            (collection, {"id": new_id(), "name": "Other"}),
            (document, {"id": new_id()}),
            (page, {"id": new_id(), "document": document_id}),
        ):
            set_org(connection, users[0])
            with pytest.raises(DBAPIError, match="row-level security"):
                connection.execute(insert, theirs | values)
            connection.rollback()

        set_org(connection, users[1])  # a failed document leaves its content free
        connection.execute(text("UPDATE documents SET state = 'failed'"))
        connection.execute(document, theirs | {"id": new_id()})
        connection.commit()


def test_the_pack_tables_are_under_forced_row_level_security(
    postgres: tuple[str, str],
) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "0011")
    upgrade(owner)
    with connect(owner) as connection:
        for table, expected in (
            ("pack_versions", {"SELECT", "INSERT", "UPDATE"}),  # ledger entries name a version
            ("pack_files", {"SELECT", "INSERT"}),  # its bytes are what the hash covers
        ):
            flags = connection.execute(
                text(
                    "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                    " WHERE relname = :table"
                ),
                {"table": table},
            ).one()
            granted = connection.execute(
                text(
                    "SELECT privilege_type FROM information_schema.role_table_grants"
                    " WHERE table_name = :table AND grantee = 'fource_app'"
                ),
                {"table": table},
            ).scalars()
            assert (tuple(flags), set(granted)) == ((True, True), expected), table


async def test_the_app_role_cannot_reach_another_organisations_packs(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    version = text(
        "INSERT INTO pack_versions (id, org_id, created_at, pack_id, version, sha256, kind,"
        " risk_tier, manifest, signatures, rule_packs, file_count, size_bytes, active) VALUES"
        " (:id, :org, now(), 'example-department', :version, :sha, 'cross', 1, '{}', '{}',"
        " '[]', 1, 1, :active)"
    )
    file = text(
        "INSERT INTO pack_files (id, org_id, created_at, version_id, path, size, sha256,"
        " content) VALUES (:id, :org, now(), :of, 'pack.yaml', 1, :sha, :content)"
    )
    theirs = {"org": orgs[1], "version": "0.1.0", "active": True, "sha": "0" * 64, "content": b"x"}
    with connect(postgres[1]) as connection:
        set_org(connection, orgs[1])
        version_id = new_id()
        connection.execute(version, theirs | {"id": version_id})
        connection.execute(file, theirs | {"id": new_id(), "of": version_id})
        connection.execute(version, theirs | {"id": new_id(), "version": "0.2.0", "active": False})
        connection.commit()

        set_org(connection, orgs[1])
        with pytest.raises(DBAPIError, match="pack_versions_one_active"):
            connection.execute(version, theirs | {"id": new_id(), "version": "0.3.0"})
        connection.rollback()
        for statement in (
            "DELETE FROM pack_versions",
            "DELETE FROM pack_files",
            "UPDATE pack_files SET size = 2",
        ):
            set_org(connection, orgs[1])
            with pytest.raises(DBAPIError, match="permission denied"):
                connection.execute(text(statement))
            connection.rollback()

        set_org(connection, orgs[0])
        for table in ("pack_versions", "pack_files"):
            count = connection.execute(text(f"SELECT count(*) FROM {table}")).scalar()
            assert count == 0, table
        assert connection.execute(text("UPDATE pack_versions SET active = false")).rowcount == 0
        connection.rollback()
        for insert, values in ((version, {}), (file, {"of": version_id})):
            set_org(connection, orgs[0])
            with pytest.raises(DBAPIError, match="row-level security"):
                connection.execute(insert, theirs | values | {"id": new_id()})
            connection.rollback()


@pytest.fixture
async def pg_packs(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> AsyncIterator[tuple[Database, httpx.AsyncClient, httpx.AsyncClient]]:
    """The app as the app role, with stand-ins for the pack checks, and a client each for an
    Admin and a Viewer. A route that fails answers 500, as the server would."""
    settings = Settings(secret_key=SecretStr(SECRET), database_url=SecretStr(postgres[1]))
    checks = PackChecks(fakes.FakeVerifier(), {"rules": fakes.FakeRunner("rules")})
    app = create_app(settings, packs=checks)
    database: Database = app.state.database
    people = {"zoe": Role.ADMIN, "ada": Role.VIEWER}
    async with database.org_session(orgs[0]) as session:
        for name, role in people.items():
            email = f"{name}@example.com"
            await create_user(session, email=email, password=PASSWORD, roles=[role])
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with (
        httpx.AsyncClient(transport=transport, base_url="http://test") as admin,
        httpx.AsyncClient(transport=transport, base_url="http://test") as viewer,
    ):
        for client, name in zip((admin, viewer), people, strict=True):
            body = {"email": f"{name}@example.com", "password": PASSWORD}
            assert (await client.post("/api/auth/signin", json=body)).status_code == 200
        admin.headers["X-CSRF-Token"] = admin.cookies["fource_csrf"]
        yield database, admin, viewer
    await database.dispose()


async def test_a_pack_id_with_a_nul_is_not_found_on_postgres(
    pg_packs: tuple[Database, httpx.AsyncClient, httpx.AsyncClient],
) -> None:
    """PostgreSQL text can't hold a NUL, so such an id must be answered without asking it."""
    _, admin, viewer = pg_packs
    path = "/api/packs/%00"
    answers = [await viewer.get(path), await admin.get(path)]
    answers += [await admin.patch(path, json={"active": active}) for active in (True, False)]
    told = [(answer.status_code, answer.json()["error"]["code"]) for answer in answers]
    assert told == [(404, "pack_not_found")] * 4


async def test_packs_are_installed_activated_and_retired_on_postgres(
    orgs: tuple[uuid.UUID, uuid.UUID],
    pg_packs: tuple[Database, httpx.AsyncClient, httpx.AsyncClient],
) -> None:
    """The whole path as the app role: the JSON columns are compared with the stored files, and
    the rows are updated under row-level security."""
    database, admin, viewer = pg_packs
    names = ("example-department", "example-sector")
    for name in names:
        async with database.org_session(orgs[0]) as session:
            await install_pack(session, load_pack(PACK_TEST_DATA / "packs" / name), by=None)
    department, sector = (f"/api/packs/{name}" for name in names)

    async def turn(path: str, active: bool) -> tuple[int, str | None]:
        answer = await admin.patch(path, json={"active": active})
        return answer.status_code, answer.json().get("error", {}).get("code")

    assert await turn(sector, True) == (409, "pack_needs")
    assert await turn(department, True) == (200, None)
    assert await turn(sector, True) == (200, None)
    assert await turn(department, False) == (409, "pack_needed_by")
    assert await turn(sector, False) == (200, None)
    assert await turn(department, False) == (200, None)
    listed = (await viewer.get("/api/packs")).json()["packs"]
    assert [(pack["id"], pack["active"]) for pack in listed] == [(name, False) for name in names]
    detail = (await viewer.get(sector)).json()
    assert listed[1].items() <= detail.items()
    async with database.org_session(orgs[0]) as session:
        await session.execute(update(PackVersion).values(risk_tier=3))
    assert await turn(department, True) == (409, "pack_altered")


async def switched_while_locked(
    postgres: tuple[str, str], org: uuid.UUID, client: httpx.AsyncClient, statement: str
) -> tuple[httpx.Response, int, list[str]]:
    """Ada, an Admin, turns sign-up off while another transaction holds the organisation lock
    and runs `statement`; once her change is seen waiting, that transaction commits. Gives
    back her answer, the rows of settings and the actors of every config.change."""
    database = Database(postgres[1])

    async def a_lock_waits() -> bool:
        async with database.session() as session:
            waiting = text(  # in this test's database only: others share the server
                "SELECT count(*) FROM pg_locks WHERE NOT granted AND pid IN"
                " (SELECT pid FROM pg_stat_activity WHERE datname = current_database())"
            )
            return (await session.execute(waiting)).scalar_one() > 0

    try:
        async with database.org_session(org) as session:
            await create_user(
                session, email="ada@example.com", password=PASSWORD, roles=[Role.ADMIN]
            )
        body = {"email": "ada@example.com", "password": PASSWORD}
        assert (await client.post("/api/auth/signin", json=body)).status_code == 200
        headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
        async with database.org_session(org) as holder:
            await lock_org(holder)
            await holder.execute(text(statement), {"id": new_id(), "org": org})
            racing = asyncio.create_task(
                client.patch("/api/admin/settings", json={"signup": "off"}, headers=headers)
            )
            async with asyncio.timeout(10):
                while not racing.done() and not await a_lock_waits():
                    await asyncio.sleep(0.05)
        answer = await racing
        async with database.org_session(org) as session:
            rows = (await session.execute(text("SELECT count(*) FROM org_settings"))).scalar_one()
            changes = [
                entry.actor
                async for entry in read_entries(session)
                if entry.type == EntryType.CONFIG_CHANGE
            ]
    finally:
        await database.dispose()
    return answer, rows, changes


async def test_a_switch_change_waits_for_one_made_meanwhile_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID], pg_client: httpx.AsyncClient
) -> None:
    """The other transaction turns sign-up off first, so Ada's change finds it off already and
    records nothing: one row of settings, and no second write racing the first."""
    statement = (
        "INSERT INTO org_settings (id, org_id, created_at, signup) VALUES (:id, :org, now(), 'off')"
    )
    answer, rows, changes = await switched_while_locked(postgres, users[0], pg_client, statement)
    assert (answer.status_code, answer.json()["signup"]) == (200, "off")
    assert (rows, changes) == (1, [])


async def test_an_admin_who_loses_the_role_meanwhile_cannot_change_the_switch_on_postgres(
    postgres: tuple[str, str], users: tuple[uuid.UUID, uuid.UUID], pg_client: httpx.AsyncClient
) -> None:
    """The other transaction makes Ada a Viewer, so once her change has the lock she is no
    longer an Admin, and it is refused."""
    statement = "UPDATE users SET roles = '[\"Viewer\"]' WHERE email = 'ada@example.com'"
    answer, rows, changes = await switched_while_locked(postgres, users[0], pg_client, statement)
    assert (answer.status_code, answer.json()["error"]["code"]) == (403, "forbidden")
    assert (rows, changes) == (0, [])


def test_the_last_sign_in_time_leaves_the_users_table_as_it_was(postgres: tuple[str, str]) -> None:
    owner, _ = postgres
    upgrade(owner)
    downgrade(owner, "0007")
    upgrade(owner)
    with connect(owner) as connection:
        flags = connection.execute(
            text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = 'users'")
        ).one()
        granted = connection.execute(
            text(
                "SELECT privilege_type FROM information_schema.role_table_grants"
                " WHERE table_name = 'users' AND grantee = 'fource_app'"
            )
        ).scalars()
        privileges = set(granted)
        column = connection.execute(
            text(
                "SELECT data_type, is_nullable FROM information_schema.columns"
                " WHERE table_name = 'users' AND column_name = 'last_signin_at'"
            )
        ).one()
    assert tuple(flags) == (True, True)
    assert privileges == {"SELECT", "INSERT", "UPDATE", "DELETE"}
    assert tuple(column) == ("timestamp without time zone", "YES")


async def test_the_organisation_lock_holds_one_organisation_at_a_time_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])  # the app role, under row-level security
    order: list[str] = []

    async def lock(org_id: uuid.UUID, label: str) -> None:
        async with database.org_session(org_id) as session:
            await lock_org(session)
            order.append(label)

    try:
        async with database.org_session(orgs[0]) as session:
            await lock_org(session)
            same = asyncio.create_task(lock(orgs[0], "same organisation"))
            await asyncio.wait_for(lock(orgs[1], "other organisation"), 10)  # not held back
            await asyncio.sleep(0.5)
            order.append("first ends")
        await asyncio.wait_for(same, 10)
    finally:
        await database.dispose()
    assert order == ["other organisation", "first ends", "same organisation"]


async def test_two_setups_at_once_make_one_admin_on_postgres(
    postgres: tuple[str, str], orgs: tuple[uuid.UUID, uuid.UUID]
) -> None:
    database = Database(postgres[1])

    async def attempt(email: str) -> object:
        async with database.org_session(orgs[0]) as session:
            return await set_up(
                session,
                code=setup_code(SECRET, orgs[0]),
                email=email,
                password=PASSWORD,
                display_name="",
                secret=SECRET,
                ttl=timedelta(hours=8),
                address="10.0.0.7",
            )

    try:
        outcomes = await asyncio.gather(
            attempt("ada@example.com"), attempt("grace@example.com"), return_exceptions=True
        )
        async with database.org_session(orgs[0]) as session:
            users = (await session.execute(text("SELECT count(*) FROM users"))).scalar_one()
    finally:
        await database.dispose()
    assert sorted(type(outcome).__name__ for outcome in outcomes) == ["SetupDone", "SignedIn"]
    assert users == 1
