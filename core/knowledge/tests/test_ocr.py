"""OCR: pages with no text, handed by ingest to a vision model behind the gateway. The model
server is a stand-in in the test's own process, and the PDFs are read in real child processes."""

import importlib.util
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from fource.common import Settings, new_id
from fource.db import Database
from fource.identity import User
from fource.jobs import Job, Worker
from fource.knowledge import (
    INGEST,
    Classification,
    Document,
    DocumentPage,
    Limits,
    NoScanner,
    OcrSetup,
    Reader,
    add_document,
    create_collection,
    ingest_handler,
)
from fource.ledger import Entry, read_entries
from fource.models import Gateway, open_gateway
from fource.storage import Storage

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
MODEL = "vision-model"
FIXTURES = Path(__file__).parent / "fixtures"
_SPEC = importlib.util.spec_from_file_location("make_pdf", FIXTURES / "make_pdf.py")
assert _SPEC is not None and _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
make_pdf = _MODULE.make_pdf


class FakeModel:
    """A llama.cpp server that serves one model and keeps every request."""

    def __init__(self, *, vision: bool = True) -> None:
        self.requests: list[httpx.Request] = []
        self.lists: dict[str, object] = {
            "/v1/models": {"models": [], "data": [{"id": MODEL, "meta": {"n_ctx": 4096}}]},
            "/props": {"modalities": {"vision": vision}},
        }

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json=self.lists[request.url.path])


def gateway(fake: FakeModel, **more: Any) -> Gateway:
    server = {"model_server_url": "http://models.test/v1", "model_server_kind": "llamacpp"}
    settings = Settings.model_validate({"secret_key": "x" * 40} | server | more)
    return open_gateway(settings, transport=httpx.MockTransport(fake))


def limits(cap: int = 200) -> Limits:
    return Limits(
        max_pages=50, parse_seconds=60, scan_seconds=90, ocr_max_pages=cap, ocr_image_px=300
    )


@pytest.fixture(autouse=True)
def no_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # no .env file of the developer's


async def upload(orgs: Orgs, storage: Storage, pages: object) -> Document:
    database, org_id, _ = orgs
    make_pdf(Path("scan.pdf"), pages)
    owner = new_id()

    async def chunks() -> AsyncIterator[bytes]:
        yield Path("scan.pdf").read_bytes()

    async with database.org_session(org_id) as session:
        session.add(User(id=owner, email=f"{owner.hex}@example.com", password_hash="x"))
        await session.flush()
        collection = await create_collection(
            session,
            name="Scans",
            description="",
            classification=Classification.INTERNAL,
            owner=owner,
        )
        added = await add_document(
            session,
            storage,
            collection,
            chunks(),
            name="scan.pdf",
            kind="pdf",
            max_bytes=1_000_000,
            actor=owner,
        )
    return added.document


async def ingest(orgs: Orgs, storage: Storage, ocr: OcrSetup | None, cap: int = 200) -> None:
    """The ingest job alone, so what it leaves for OCR can be seen."""
    database = orgs[0]
    handler = ingest_handler(database, storage, NoScanner(), Reader(limits(cap)), limits(cap), ocr)
    await Worker(database, {INGEST: handler}).run_once()


async def rows[Row](orgs: Orgs, model: type[Row]) -> list[Row]:
    async with orgs[0].org_session(orgs[1]) as session:
        return list(await session.scalars(select(model)))


async def pages_of(orgs: Orgs) -> list[tuple[int, str, str]]:
    found = await rows(orgs, DocumentPage)
    return sorted((page.number, page.source, page.text) for page in found)


async def entries(orgs: Orgs, kind: str) -> list[Entry]:
    async with orgs[0].org_session(orgs[1]) as session:
        return [entry async for entry in read_entries(session) if entry.type == kind]


async def test_textless_pages_wait_for_an_ocr_job(orgs: Orgs, storage: Storage) -> None:
    added = await upload(orgs, storage, [[(72, 700, "Typed")], None, None])
    await ingest(orgs, storage, OcrSetup(gateway(FakeModel()), MODEL))

    assert await pages_of(orgs) == [(1, "text", "Typed"), (2, "pending", ""), (3, "pending", "")]
    [document] = await rows(orgs, Document)
    assert (document.state, document.page_count, document.ocr_pages) == ("parsing", 3, None)
    [job] = [job for job in await rows(orgs, Job) if job.kind == "knowledge.ocr"]
    assert (job.id, job.key) == (document.job_id, f"knowledge.ocr:{added.id}:2")
    assert job.payload == {"document": str(added.id), "actor": str(document.added_by)}
    assert await entries(orgs, "knowledge.document.parse") == []


@pytest.mark.parametrize("missing", ["model", "server"])
async def test_without_a_model_a_scan_fails_before_any_call(
    orgs: Orgs, storage: Storage, missing: str
) -> None:
    await upload(orgs, storage, [None])
    fake = FakeModel()
    off = OcrSetup(gateway(fake, model_server_url=None), MODEL)
    await ingest(orgs, storage, None if missing == "model" else off)

    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code) == ("failed", "no_ocr_model")
    assert document.reason and "FOURCE_KNOWLEDGE_OCR_MODEL" in document.reason
    [entry] = await entries(orgs, "knowledge.document.parse")
    assert entry.refs["reason_code"] == "no_ocr_model"
    assert fake.requests == []
    assert [job.kind for job in await rows(orgs, Job)] == ["knowledge.ingest"]


@pytest.mark.parametrize(("cap", "code"), [(2, None), (1, "ocr_limit"), (0, None)])
async def test_more_textless_pages_than_the_cap_are_not_read(
    orgs: Orgs, storage: Storage, cap: int, code: str | None
) -> None:
    await upload(orgs, storage, [None, None])
    fake = FakeModel()
    await ingest(orgs, storage, OcrSetup(gateway(fake), MODEL), cap)

    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code) == ("failed" if code else "parsing", code)
    queued = [job for job in await rows(orgs, Job) if job.kind == "knowledge.ocr"]
    assert len(queued) == (0 if code else 1)
    if code:
        assert document.reason and document.reason.startswith("2 pages")
        assert "FOURCE_KNOWLEDGE_OCR_MAX_PAGES" in document.reason
        assert len(await entries(orgs, "knowledge.document.parse")) == 1
    assert fake.requests == []
