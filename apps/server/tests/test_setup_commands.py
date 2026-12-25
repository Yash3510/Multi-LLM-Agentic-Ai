"""The setup code on the console (ADR-0048, point 2): `fource-server setup-code` prints it
alone, and `serve` prints it once before it starts, while setup is open."""

import asyncio
import hashlib
import io
import logging
import sqlite3
import uuid
from pathlib import Path

import pytest
from sqlalchemy.exc import DatabaseError, DBAPIError, OperationalError, ProgrammingError

from fource.common import Settings
from fource.db import Database
from fource.identity import setup_code
from fource.server import cli, setup_commands

SECRET = "s" * 40  # the settings fixture's
NOT_MIGRATED = "The database isn't set up yet: run `just migrate` first.\n"


class DriverError(Exception):
    """What a driver's error carries: PostgreSQL's SQLSTATE."""

    def __init__(self, sqlstate: str) -> None:
        super().__init__("driver text")
        self.sqlstate = sqlstate


@pytest.fixture
def migrated(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Settings:
    """The conftest's migrated database, which the command line reads from the environment."""
    monkeypatch.setenv("FOURCE_SECRET_KEY", SECRET)
    monkeypatch.setenv("FOURCE_DATABASE_URL", settings.database_url.get_secret_value())
    return settings


def code_of(tmp_path: Path) -> str:
    """The setup code of the migrated database's organisation."""
    query = "SELECT id FROM orgs WHERE slug = 'default'"
    (org_id,) = sqlite3.connect(tmp_path / "fource.db").execute(query).fetchone()
    return setup_code(SECRET, uuid.UUID(org_id))


def put_in_state(state: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Makes the database the command line reads one in the given state."""
    if state == "set up":
        monkeypatch.setattr("getpass.getpass", lambda prompt="": "correct horse battery")
        assert cli.main(["create-user", "ada@example.com", "--role", "Admin"]) == 0
    elif state == "bare":  # never migrated
        bare = f"sqlite+aiosqlite:///{(tmp_path / 'bare.db').as_posix()}"
        monkeypatch.setenv("FOURCE_DATABASE_URL", bare)
    elif state == "no organisation":
        monkeypatch.setenv("FOURCE_ORG", "nowhere")


def fail_with(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    """Makes the first read, the organisation's id, raise `error`. A real unreachable address
    won't do: on Windows the selector loop waits out psycopg's connect timeout."""

    async def fail(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr(Database, "org_id", fail)


def test_setup_code_prints_only_the_code_while_setup_is_open(
    migrated: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "fource.db"
    before = hashlib.sha256(database.read_bytes()).digest()
    assert cli.main(["setup-code"]) == 0
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == (code_of(tmp_path) + "\n", "")
    assert hashlib.sha256(database.read_bytes()).digest() == before  # it only reads


@pytest.mark.parametrize(
    ("state", "said"),
    [
        ("set up", "Setup is closed: this server already has an account.\n"),
        ("bare", NOT_MIGRATED),
        ("no organisation", NOT_MIGRATED),
    ],
)
def test_setup_code_otherwise_says_why_on_stderr_and_prints_no_code(
    migrated: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
    said: str,
) -> None:
    put_in_state(state, tmp_path, monkeypatch)
    capsys.readouterr()
    assert cli.main(["setup-code"]) == 1
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == ("", said)


@pytest.mark.parametrize(
    ("kind", "sqlstate", "said"),
    [
        (ProgrammingError, "42P01", NOT_MIGRATED),  # no such table
        (ProgrammingError, "42703", NOT_MIGRATED),  # no such column
        (ProgrammingError, "42501", "Could not read the database: ProgrammingError.\n"),
        (OperationalError, "08006", "Could not read the database: OperationalError.\n"),
    ],
)
def test_setup_code_tells_a_database_not_migrated_from_one_it_cannot_read(
    migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: type[DBAPIError],
    sqlstate: str,
    said: str,
) -> None:
    """PostgreSQL reports a missing table or column as a ProgrammingError. Any other error is
    named by its class alone: its text can quote the statement or the connection."""
    fail_with(monkeypatch, kind("SELECT 1", None, DriverError(sqlstate)))
    assert cli.main(["setup-code"]) == 1
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == ("", said)


@pytest.mark.parametrize(
    "error",
    [
        PermissionError(13, "Permission denied"),  # a SQLite folder it may not create
        DatabaseError("SELECT 1", None, DriverError("XX001")),  # a file that isn't a database
    ],
)
def test_setup_code_says_one_line_however_the_database_fails(
    migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    fail_with(monkeypatch, error)
    assert cli.main(["setup-code"]) == 1
    printed = capsys.readouterr()
    said = f"Could not read the database: {type(error).__name__}.\n"
    assert (printed.out, printed.err) == ("", said)


def printed_before_start(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *options: str
) -> list[str]:
    """Runs serve with Uvicorn replaced: what serve had printed each time it started Uvicorn."""
    printed: list[str] = []

    def start(*args: object, **kwargs: object) -> None:
        printed.append(capsys.readouterr().out)

    monkeypatch.setattr("uvicorn.run", start)
    capsys.readouterr()
    assert cli.main(["serve", *options]) == 0
    assert capsys.readouterr().out == ""  # nothing more after it
    return printed


def line_with(code: str) -> str:
    said = "This server has no account yet. Open it in a browser and enter this setup code"
    return f"{said}: {code}\n"


def test_serve_shows_the_setup_code_once_before_it_starts_while_setup_is_open(
    migrated: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """In the command's own process, before Uvicorn starts, so the restarts of --reload never
    print it again; on the console only, never through logging."""
    caplog.set_level(logging.DEBUG)
    code = code_of(tmp_path)
    assert printed_before_start(monkeypatch, capsys, "--reload") == [line_with(code)]
    assert code not in caplog.text


def test_serve_flushes_the_code_before_it_starts(
    migrated: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A piped stdout (a journal, `docker logs`) holds a line until its buffer fills, which a
    quiet server may never do."""
    piped = io.BytesIO()
    monkeypatch.setattr("sys.stdout", io.TextIOWrapper(piped, encoding="utf-8", newline=""))
    arrived: list[bytes] = []

    def start(*args: object, **kwargs: object) -> None:
        arrived.append(piped.getvalue())

    monkeypatch.setattr("uvicorn.run", start)
    assert cli.main(["serve"]) == 0
    assert arrived == [line_with(code_of(tmp_path)).encode()]


@pytest.mark.parametrize("state", ["set up", "bare", "no organisation"])
def test_serve_prints_no_code_and_still_starts_unless_setup_is_open(
    migrated: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
) -> None:
    put_in_state(state, tmp_path, monkeypatch)
    assert printed_before_start(monkeypatch, capsys) == [""]


@pytest.mark.parametrize(
    "error",
    [
        OperationalError("SELECT 1", None, DriverError("08006")),  # unreachable
        ProgrammingError("SELECT 1", None, DriverError("42P01")),  # PostgreSQL, not migrated
        PermissionError(13, "Permission denied"),  # a SQLite folder it may not create
    ],
)
def test_serve_still_starts_when_the_database_cannot_be_read(
    migrated: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    """The server reports its database itself once it starts."""
    fail_with(monkeypatch, error)
    assert printed_before_start(monkeypatch, capsys) == [""]


def test_serve_starts_without_the_code_when_the_database_is_slow_to_answer(
    migrated: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A database that never answers holds a driver for minutes (130 seconds for psycopg),
    and start-up makes its own connection next."""
    read_org_id = Database.org_id

    async def slowly(database: Database, slug: str) -> uuid.UUID | None:
        await asyncio.sleep(1)
        return await read_org_id(database, slug)

    monkeypatch.setattr(Database, "org_id", slowly)
    monkeypatch.setattr(setup_commands, "_SERVE_WAIT_SECONDS", 0.05, raising=False)
    assert printed_before_start(monkeypatch, capsys) == [""]
