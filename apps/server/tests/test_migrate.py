import os
import sqlite3
import uuid
from pathlib import Path

import pytest
from pydantic import SecretStr

from fource.common import Settings
from fource.knowledge import Collection, Document, DocumentPage
from fource.packs import PackVersion, PackVersionFile
from fource.server.migrate import alembic_config, downgrade, migration_url, upgrade


def tables(path: Path) -> set[str]:
    rows = sqlite3.connect(path).execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    return {name for (name,) in rows}


def test_migrations_go_up_down_and_up_again(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    expected = {"users", "revoked_tokens", "ledger_entries", "ledger_heads", "jobs", "stored_files"}
    expected |= {"collections", "documents", "document_pages"}
    expected |= {"pack_versions", "pack_files"}
    assert expected | {"orgs"} <= tables(path)
    slugs = sqlite3.connect(path).execute("SELECT slug FROM orgs").fetchall()
    assert slugs == [("default",)]
    downgrade(url, "base")
    assert "orgs" not in tables(path)
    assert not expected & tables(path)
    upgrade(url)
    assert "orgs" in tables(path)


def test_migrating_creates_the_folder_of_a_new_sqlite_file(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    assert "orgs" in tables(path)


def test_a_percent_sign_in_the_url_reaches_alembic_intact() -> None:
    url = "postgresql+psycopg://fource:pa%25ss@localhost:5432/fource"
    assert alembic_config(url).get_main_option("sqlalchemy.url") == url


def test_migrations_use_the_admin_url_when_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env from the repository
    for name in [n for n in os.environ if n.startswith("FOURCE_")]:
        monkeypatch.delenv(name)
    settings = Settings(
        secret_key=SecretStr("s" * 40),
        database_url=SecretStr("postgresql+psycopg://fource_app:a@localhost/fource"),
        database_admin_url=SecretStr("postgresql+psycopg://fource:o@localhost/fource"),
    )
    assert migration_url(settings) == "postgresql+psycopg://fource:o@localhost/fource"
    plain = Settings(
        secret_key=SecretStr("s" * 40), database_url=SecretStr("sqlite+aiosqlite:///x")
    )
    assert migration_url(plain) == "sqlite+aiosqlite:///x"


def test_the_ledger_refuses_updates_and_deletes_on_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    connection = sqlite3.connect(path)
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    connection.execute(
        "INSERT INTO ledger_entries (id, org_id, created_at, seq, at, type, actor, refs, prev,"
        " hash) VALUES (?, ?, '2026-11-14 10:22:31', 1, '2026-11-14 10:22:31', 'checkpoint',"
        " 'system', '{}', ?, ?)",
        (uuid.uuid4().hex, org_id, "0" * 64, "1" * 64),
    )
    connection.commit()
    for statement in [
        "UPDATE ledger_entries SET actor = 'anonymous'",
        "DELETE FROM ledger_entries",
    ]:
        with pytest.raises(sqlite3.IntegrityError, match="insert-only"):
            connection.execute(statement)
    assert connection.execute("SELECT actor FROM ledger_entries").fetchall() == [("system",)]
    connection.close()


def add_file(connection: sqlite3.Connection, size: int = 5) -> None:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    connection.execute(
        "INSERT INTO stored_files (id, org_id, created_at, name, content_type, size, sha256,"
        " created_by) VALUES (?, ?, '2026-11-14 10:22:31', 'notes.txt', 'text/plain', ?, ?,"
        " 'system')",
        (uuid.uuid4().hex, org_id, size, "0" * 64),
    )


def test_a_negative_size_is_refused_in_the_migrated_database(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    connection = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError, match="stored_files_size"):
        add_file(connection, size=-1)
    connection.close()


def test_a_file_record_is_marked_deleted_never_deleted_on_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    connection = sqlite3.connect(path)
    add_file(connection)
    connection.commit()
    connection.execute("UPDATE stored_files SET deleted_at = '2026-11-14 11:00:00'")
    connection.commit()
    with pytest.raises(sqlite3.IntegrityError, match="never deleted"):
        connection.execute("DELETE FROM stored_files")
    assert connection.execute("SELECT deleted_at FROM stored_files").fetchall() == [
        ("2026-11-14 11:00:00",)
    ]
    connection.close()


def test_the_delete_refusal_goes_with_its_migration_and_returns(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    downgrade(url, "0006")
    connection = sqlite3.connect(path)
    add_file(connection)
    connection.execute("DELETE FROM stored_files")  # allowed again below 0007
    connection.commit()
    connection.close()
    upgrade(url)
    connection = sqlite3.connect(path)
    add_file(connection)
    with pytest.raises(sqlite3.IntegrityError, match="never deleted"):
        connection.execute("DELETE FROM stored_files")
    connection.close()


def columns(path: Path, table: str) -> set[str]:
    rows = sqlite3.connect(path).execute(f"PRAGMA table_info({table})")
    return {row[1] for row in rows}


def test_0008_adds_the_last_sign_in_time_and_takes_it_away_again(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    assert "last_signin_at" in columns(path, "users")
    downgrade(url, "0007")
    assert "last_signin_at" not in columns(path, "users")
    upgrade(url)
    assert "last_signin_at" in columns(path, "users")


def add_settings(connection: sqlite3.Connection, signup: str) -> None:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    connection.execute(
        "INSERT INTO org_settings (id, org_id, created_at, signup)"
        " VALUES (?, ?, '2026-12-25 10:22:31', ?)",
        (uuid.uuid4().hex, org_id, signup),
    )


def test_0009_keeps_one_row_of_settings_per_organisation_and_takes_it_away(
    tmp_path: Path,
) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    connection = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError, match="org_settings_signup"):
        add_settings(connection, "maybe")
    add_settings(connection, "off")
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        add_settings(connection, "approval")
    connection.close()
    downgrade(url, "0008")
    assert "org_settings" not in tables(path)
    upgrade(url)
    assert "org_settings" in tables(path)


def test_0010_gives_each_user_a_token_version_from_zero_and_takes_it_away(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url, "0009")
    connection = sqlite3.connect(path)
    connection.execute(  # a user from before the column
        "INSERT INTO users (id, org_id, created_at, email, display_name, password_hash, roles,"
        " is_active, failed_signins)"
        " SELECT ?, id, '2026-12-25 10:22:31', 'ada@example.com', '', 'x', '[]', 1, 0 FROM orgs",
        (uuid.uuid4().hex,),
    )
    connection.commit()
    connection.close()
    upgrade(url)
    stored = sqlite3.connect(path).execute("SELECT token_version FROM users").fetchall()
    assert stored == [(0,)]
    info = sqlite3.connect(path).execute("PRAGMA table_info(users)")
    (not_null,) = [row[3] for row in info if row[1] == "token_version"]
    assert not_null == 1
    downgrade(url, "0009")
    assert "token_version" not in columns(path, "users")
    upgrade(url)
    assert "token_version" in columns(path, "users")


def add_collection(connection: sqlite3.Connection, classification: str = "INTERNAL") -> str:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    collection_id = uuid.uuid4().hex
    connection.execute(
        "INSERT INTO collections (id, org_id, created_at, name, description, owner_id,"
        " classification) VALUES (?, ?, '2026-12-26 10:22:31', ?, '', ?, ?)",
        (collection_id, org_id, collection_id, uuid.uuid4().hex, classification),
    )
    return collection_id


def add_document(connection: sqlite3.Connection, collection_id: str, **values: str) -> str:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    document_id = uuid.uuid4().hex
    row = {
        "id": document_id,
        "org_id": org_id,
        "created_at": "2026-12-26 10:22:31",
        "collection_id": collection_id,
        "file_id": uuid.uuid4().hex,
        "kind": "txt",
        "sha256": "0" * 64,
        "state": "scanning",
        "added_by": uuid.uuid4().hex,
    } | values
    marks = ", ".join("?" * len(row))
    connection.execute(
        f"INSERT INTO documents ({', '.join(row)}) VALUES ({marks})", tuple(row.values())
    )
    return document_id


def add_page(connection: sqlite3.Connection, document_id: str, source: str = "text") -> None:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    connection.execute(
        "INSERT INTO document_pages (id, org_id, created_at, document_id, number, width, height,"
        " source, text, blocks) VALUES (?, ?, '2026-12-26 10:22:31', ?, 1, 595, 842, ?, '',"
        " '[]')",
        (uuid.uuid4().hex, org_id, document_id, source),
    )


def test_0011_makes_the_columns_the_models_name(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    for model in (Collection, Document, DocumentPage):
        named = {column.name for column in model.__table__.columns}
        assert columns(path, model.__tablename__) == named


def test_0011_refuses_what_the_models_refuse(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    connection = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError, match="collections_classification"):
        add_collection(connection, "SECRET")
    collection_id = add_collection(connection)
    for column in ("classification", "state", "reason_code", "scan"):
        with pytest.raises(sqlite3.IntegrityError, match=f"documents_{column}"):
            add_document(connection, collection_id, **{column: "other"})
    add_document(connection, collection_id, state="failed")
    add_document(connection, collection_id, removed_at="2026-12-26 11:00:00")
    document_id = add_document(connection, collection_id)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        add_document(connection, collection_id)
    with pytest.raises(sqlite3.IntegrityError, match="document_pages_source"):
        add_page(connection, document_id, "other")
    add_page(connection, document_id)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        add_page(connection, document_id)
    connection.close()


def test_collections_and_documents_are_never_deleted_on_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    connection = sqlite3.connect(path)
    add_page(connection, add_document(connection, add_collection(connection)))
    connection.commit()
    connection.execute("DELETE FROM document_pages")  # pages go when a document is removed
    for table in ("documents", "collections"):
        with pytest.raises(sqlite3.IntegrityError, match=f"{table} rows are never deleted"):
            connection.execute(f"DELETE FROM {table}")
    connection.close()
    downgrade(url, "0010")
    assert not {"collections", "documents", "document_pages"} & tables(path)
    upgrade(url)
    connection = sqlite3.connect(path)
    add_document(connection, add_collection(connection))
    for table in ("documents", "collections"):
        with pytest.raises(sqlite3.IntegrityError, match="never deleted"):
            connection.execute(f"DELETE FROM {table}")
    connection.close()


def add_pack_version(connection: sqlite3.Connection, **values: object) -> str:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    version_id = uuid.uuid4().hex
    row = {
        "id": version_id,
        "org_id": org_id,
        "created_at": "2026-12-28 10:22:31",
        "pack_id": "example-department",
        "version": "0.1.0",
        "sha256": "0" * 64,
        "kind": "cross",
        "risk_tier": 1,
        "manifest": "{}",
        "signatures": "{}",
        "rule_packs": "[]",
        "file_count": 1,
        "size_bytes": 1,
        "active": 0,
    } | values
    marks = ", ".join("?" * len(row))
    connection.execute(
        f"INSERT INTO pack_versions ({', '.join(row)}) VALUES ({marks})", tuple(row.values())
    )
    return version_id


def add_pack_file(connection: sqlite3.Connection, version_id: str) -> None:
    (org_id,) = connection.execute("SELECT id FROM orgs").fetchone()
    connection.execute(
        "INSERT INTO pack_files (id, org_id, created_at, version_id, path, size, sha256, content)"
        " VALUES (?, ?, '2026-12-28 10:22:31', ?, 'pack.yaml', 1, ?, x'00')",
        (uuid.uuid4().hex, org_id, version_id, "0" * 64),
    )


def test_0012_makes_the_columns_the_models_name(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    for model in (PackVersion, PackVersionFile):
        named = {column.name for column in model.__table__.columns}
        assert columns(path, model.__tablename__) == named


def test_0012_refuses_what_the_models_refuse(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    upgrade(f"sqlite+aiosqlite:///{path.as_posix()}")
    connection = sqlite3.connect(path)
    for column, value in (("kind", "other"), ("risk_tier", 4)):
        with pytest.raises(sqlite3.IntegrityError, match=f"pack_versions_{column}"):
            add_pack_version(connection, **{column: value})
    version_id = add_pack_version(connection, active=1)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        add_pack_version(connection)
    add_pack_version(connection, version="0.2.0")
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        add_pack_version(connection, version="0.3.0", active=1)
    add_pack_file(connection, version_id)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        add_pack_file(connection, version_id)
    connection.close()


def test_pack_versions_and_files_are_never_deleted_on_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "fource.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade(url)
    connection = sqlite3.connect(path)
    add_pack_file(connection, add_pack_version(connection))
    connection.commit()
    connection.execute("UPDATE pack_versions SET active = 1")  # activation flips it
    for table in ("pack_files", "pack_versions"):
        with pytest.raises(sqlite3.IntegrityError, match=f"{table} rows are never deleted"):
            connection.execute(f"DELETE FROM {table}")
    with pytest.raises(sqlite3.IntegrityError, match="pack_files rows are never changed"):
        connection.execute("UPDATE pack_files SET content = x'01'")
    connection.close()
    downgrade(url, "0011")
    assert not {"pack_versions", "pack_files"} & tables(path)
    upgrade(url)
    assert {"pack_versions", "pack_files"} <= tables(path)
