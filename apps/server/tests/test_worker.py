import asyncio
import os
import signal
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)

from fource.common import Settings
from fource.db import Database
from fource.identity import Role, create_user
from fource.jobs import Handler, Worker
from fource.knowledge import OcrSetup
from fource.models import Gateway
from fource.server import cli
from fource.server.main import create_app
from fource.server.migrate import upgrade
from fource.server.worker import run_worker, stop_handler
from fource.storage import open_storage

pytestmark = pytest.mark.anyio


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)  # no .env from the repository
    for name in [n for n in os.environ if n.startswith("FOURCE_")]:
        monkeypatch.delenv(name)  # a shell's settings must never reach a real database
    monkeypatch.setenv("FOURCE_SECRET_KEY", "s" * 40)
    database = tmp_path / "worker.db"
    monkeypatch.setenv("FOURCE_DATABASE_URL", f"sqlite+aiosqlite:///{database.as_posix()}")
    return database


def test_with_nothing_scheduled_the_worker_has_nothing_to_do(
    env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["migrate"])
    assert cli.main(["worker", "--once"]) == 0
    assert "Ran 0 job attempts." in capsys.readouterr().out


def test_scheduled_checkpoints_need_the_signing_key(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["migrate"])
    monkeypatch.setenv("FOURCE_LEDGER_CHECKPOINT_MINUTES", "60")
    assert cli.main(["worker", "--once"]) == 1
    assert "just ledger keygen" in capsys.readouterr().out


def rsa_key() -> bytes:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())


@pytest.mark.parametrize("kind", ["garbage", "rsa"])
def test_a_key_file_that_is_not_an_ed25519_key_is_refused_without_its_contents(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    cli.main(["migrate"])
    path = env.parent / "not-a-key.pem"
    if kind == "garbage":
        marker = "marker-4f1d9c-from-the-key-file"
        path.write_text(f"-----BEGIN PRIVATE KEY-----\n{marker}\n-----END PRIVATE KEY-----\n")
    else:
        content = rsa_key()
        path.write_bytes(content)
        marker = content.decode().splitlines()[1]  # a line of the key itself
    monkeypatch.setenv("FOURCE_LEDGER_KEY_FILE", str(path))
    monkeypatch.setenv("FOURCE_LEDGER_CHECKPOINT_MINUTES", "60")
    capsys.readouterr()
    assert cli.main(["worker", "--once"]) == 1
    captured = capsys.readouterr()
    assert str(path) in captured.out  # says which file
    assert marker not in captured.out + captured.err  # never what is in it


def test_the_worker_on_a_database_that_is_not_set_up_says_so(
    env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["worker", "--once"]) == 1
    assert "just migrate" in capsys.readouterr().out


# Erasing files needs stored_files (migration 0006), and reading documents needs documents (0011).
@pytest.mark.parametrize("revision", ["0005", "0010"])
def test_the_worker_on_a_database_without_a_table_it_needs_says_so(
    env: Path, capsys: pytest.CaptureFixture[str], revision: str
) -> None:
    upgrade(f"sqlite+aiosqlite:///{env.as_posix()}", revision)
    assert cli.main(["worker", "--once"]) == 1
    assert "just migrate" in capsys.readouterr().out


async def _store_then_delete(env: Path) -> Path:
    settings = Settings()
    database = Database(settings.database_url.get_secret_value())
    storage = open_storage(settings)
    try:
        org_id = await database.org_id(settings.org)
        assert org_id is not None

        async def chunks() -> AsyncIterator[bytes]:
            yield b"erase me"

        async with database.org_session(org_id) as session:
            info = await storage.put(
                session, chunks(), name="a", content_type="text/plain", actor="system"
            )
        async with database.org_session(org_id) as session:
            await storage.delete(session, info.id, actor="system")
        return settings.data_dir / "files" / org_id.hex / info.id.hex
    finally:
        await storage.close()
        await database.dispose()


def test_the_worker_erases_the_bytes_of_a_deleted_file(
    env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["migrate"])
    path = asyncio.run(_store_then_delete(env))
    assert path.exists()
    assert cli.main(["worker", "--once"]) == 0
    assert "Ran 1 job attempt." in capsys.readouterr().out
    assert not path.exists()


def test_the_worker_on_a_database_migrated_only_to_slice_2_says_so(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # An install upgraded from slice 2 has orgs and the ledger but no jobs table. With scheduled
    # checkpoints on, a pass over it would fail again and again behind the worker's guard.
    upgrade(f"sqlite+aiosqlite:///{env.as_posix()}", "0004")
    monkeypatch.setenv("FOURCE_LEDGER_CHECKPOINT_MINUTES", "1")
    assert cli.main(["ledger", "keygen"]) == 0
    capsys.readouterr()
    assert cli.main(["worker", "--once"]) == 1
    assert "just migrate" in capsys.readouterr().out


async def test_the_worker_reads_an_uploaded_document(settings: Settings) -> None:
    app = create_app(settings)
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    login = {"email": "ada@example.com", "password": "correct horse battery"}
    async with database.org_session(org_id) as session:
        await create_user(session, roles=[Role.VIEWER], **login)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post("/api/auth/signin", json=login)
        csrf = {"X-CSRF-Token": client.cookies["fource_csrf"]}
        made = await client.post("/api/collections", json={"name": "Handbooks"}, headers=csrf)
        collection = f"/api/collections/{made.json()['id']}"
        path = f"{collection}/documents?name=notes.txt"
        sent = await client.post(path, content=b"Restarted at 04:25.\n", headers=csrf)
        assert sent.status_code == 201

        assert await run_worker(settings, once=True) == 0
        [document] = (await client.get(collection)).json()["documents"]
    await database.dispose()
    assert (document["state"], document["scan"]) == ("parsed", "not_scanned")


@pytest.mark.parametrize(("model", "code"), [("/models/x.gguf", 1), ("vision-model", 0)])
def test_the_worker_checks_the_ocr_model_and_closes_the_gateway_it_opens(
    env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    model: str,
    code: int,
) -> None:
    cli.main(["migrate"])
    monkeypatch.setenv("FOURCE_KNOWLEDGE_OCR_MODEL", model)
    closed: list[Gateway] = []
    given: list[OcrSetup | None] = []

    class Spied(Gateway):
        async def close(self) -> None:
            closed.append(self)

    def opened(_: Settings) -> Gateway:
        return Spied(None)

    def jobs(*args: object) -> dict[str, Handler]:
        given.extend(each for each in args if isinstance(each, OcrSetup))
        return {}

    monkeypatch.setattr("fource.server.worker.open_gateway", opened)
    monkeypatch.setattr("fource.server.worker.knowledge_jobs", jobs)
    capsys.readouterr()
    assert cli.main(["worker", "--once"]) == code

    out = capsys.readouterr().out
    if code:  # a file path would put the operator's folders in the ledger
        assert "FOURCE_KNOWLEDGE_OCR_MODEL" in out and "not a file path" in out
        assert (closed, given) == ([], [])
    else:
        [ocr] = given
        assert ocr is not None and (ocr.model, closed) == (model, [ocr.gateway])


async def test_the_first_signal_lets_the_job_finish_and_the_second_stops_at_once(
    tmp_path: Path,
) -> None:
    database = Database(f"sqlite+aiosqlite:///{(tmp_path / 'stop.db').as_posix()}")
    worker = Worker(database, {})
    task = asyncio.create_task(asyncio.sleep(30))
    on_signal = stop_handler(worker, task)
    on_signal()
    await asyncio.wait_for(worker.run(), 5)  # stopped: run() returns without a pass
    assert not task.done()
    on_signal()
    with pytest.raises(asyncio.CancelledError):
        await task
    await database.dispose()


async def test_the_stop_signals_are_handled_before_the_first_pass(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A SIGTERM during a long first pass used to kill the worker (exit 143) because the
    # handlers were installed after it. Nothing real is signalled: the loop's registration and
    # the first pass are spied on, in the order they happen.
    events: list[str] = []
    loop = asyncio.get_running_loop()

    def add_signal_handler(number: int, *_: object) -> None:
        events.append(signal.Signals(number).name)

    class Spied(Worker):
        async def run_once(self) -> int:
            events.append("pass")
            self.stop()  # one pass is enough: run() then returns at once
            return 0

    monkeypatch.setattr(loop, "add_signal_handler", add_signal_handler)
    monkeypatch.setattr("fource.server.worker.Worker", Spied)
    assert await run_worker(settings, once=False) == 0
    if sys.platform == "win32":  # no handlers there: Ctrl+C raises KeyboardInterrupt
        assert events == ["pass"]
    else:
        assert events == ["SIGINT", "SIGTERM", "pass"]
