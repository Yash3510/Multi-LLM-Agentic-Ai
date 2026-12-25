"""The setup code on the console (ADR-0048, point 2): `fource-server setup-code` prints it
alone, while setup is open."""

import hashlib
import sqlite3
import uuid
from pathlib import Path

import pytest

from fource.common import Settings
from fource.identity import setup_code
from fource.server import cli

SECRET = "s" * 40  # the settings fixture's
NOT_MIGRATED = "The database isn't set up yet: run `just migrate` first.\n"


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
