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


def test_setup_code_prints_only_the_code_while_setup_is_open(
    migrated: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "fource.db"
    before = hashlib.sha256(database.read_bytes()).digest()
    assert cli.main(["setup-code"]) == 0
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == (code_of(tmp_path) + "\n", "")
    assert hashlib.sha256(database.read_bytes()).digest() == before  # it only reads
