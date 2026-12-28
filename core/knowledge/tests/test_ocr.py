"""OCR: pages with no text, handed by ingest to a vision model behind the gateway. The model
server is a stand-in in the test's own process, and the PDFs are read in real child processes."""

import base64
import hashlib
import importlib.util
import json
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
from sqlalchemy import select, update

from fource.common import Settings, new_id, now
from fource.db import Database
from fource.identity import User
from fource.jobs import Job, Worker, enqueue
from fource.knowledge import (
    INGEST,
    OCR,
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
    knowledge_jobs,
    retry_document,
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


def answer(text: str, finish: str = "stop") -> httpx.Response:
    """A whole answer as llama.cpp's server streams it."""
    choices: list[dict[str, object]] = [
        {"delta": {"content": text}},
        {"delta": {}, "finish_reason": finish},
    ]
    events = [json.dumps({"choices": [choice]}) for choice in choices]
    return httpx.Response(200, text="".join(f"data: {each}\n\n" for each in [*events, "[DONE]"]))


class FakeModel:
    """A llama.cpp server that serves one model, keeps every request and gives each POST the
    next scripted answer."""

    def __init__(self, *answers: httpx.Response, vision: bool = True, delay: float = 0) -> None:
        self.answers = list(answers)
        self.delay = delay  # seconds before each answer
        self.requests: list[httpx.Request] = []
        self.lists: dict[str, object] = {
            "/v1/models": {"models": [], "data": [{"id": MODEL, "meta": {"n_ctx": 4096}}]},
            "/props": {"modalities": {"vision": vision}},
        }

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "POST":
            await anyio.sleep(self.delay)
            return self.answers.pop(0)
        return httpx.Response(200, json=self.lists[request.url.path])

    @property
    def posts(self) -> list[httpx.Request]:
        return [request for request in self.requests if request.method == "POST"]


def gateway(fake: FakeModel, **more: Any) -> Gateway:
    server = {"model_server_url": "http://models.test/v1", "model_server_kind": "llamacpp"}
    settings = Settings.model_validate({"secret_key": "x" * 40} | server | more)
    return open_gateway(settings, transport=httpx.MockTransport(fake))


def limits(cap: int = 200, page_seconds: int = 120) -> Limits:
    return Limits(
        max_pages=50,
        parse_seconds=60,
        scan_seconds=90,
        ocr_max_pages=cap,
        ocr_page_seconds=page_seconds,
        ocr_image_px=300,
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


async def work(orgs: Orgs, storage: Storage, ocr: OcrSetup | None, page_seconds: int = 120) -> None:
    """Every job that is due, as the worker runs them."""
    given = limits(page_seconds=page_seconds)
    jobs = knowledge_jobs(orgs[0], storage, NoScanner(), Reader(given), given, ocr)
    await Worker(orgs[0], jobs).run_once()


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


@pytest.mark.parametrize(("cap", "code"), [(200, "no_ocr_model"), (1, "ocr_limit")])
async def test_a_retry_after_the_setup_is_mended_ends_parsed(
    orgs: Orgs, storage: Storage, cap: int, code: str
) -> None:
    added = await upload(orgs, storage, [None, None])
    ocr = OcrSetup(gateway(FakeModel(answer("one"), answer("two"))), MODEL)
    await ingest(orgs, storage, None if code == "no_ocr_model" else ocr, cap)
    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code) == ("failed", code)

    async with orgs[0].org_session(orgs[1]) as session:
        await retry_document(session, added.id, actor=added.added_by)
    await work(orgs, storage, ocr)  # the worker restarted: a model, and the cap at 200

    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code, document.ocr_pages) == ("parsed", None, 2)
    assert await pages_of(orgs) == [(1, "ocr", "one"), (2, "ocr", "two")]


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


async def test_a_page_with_no_text_gets_it_from_the_model(orgs: Orgs, storage: Storage) -> None:
    await upload(orgs, storage, [[(72, 700, "Typed")], None])
    fake = FakeModel(answer("  Read from\nthe picture.\x00  "))
    await work(orgs, storage, OcrSetup(gateway(fake), MODEL))

    assert await pages_of(orgs) == [(1, "text", "Typed"), (2, "ocr", "Read from\nthe picture.")]
    [page] = [page for page in await rows(orgs, DocumentPage) if page.number == 2]
    assert page.blocks == [
        {
            "kind": "ocr",
            "text": page.text,
            "bbox": [0, 0, 612, 792],
            "model": MODEL,
            "prompt_version": 1,
        }
    ]
    [document] = await rows(orgs, Document)
    assert (document.state, document.ocr_pages, document.ocr_model) == ("parsed", 1, MODEL)
    text_sha256 = hashlib.sha256(b"Typed\n\nRead from\nthe picture.").hexdigest()
    assert document.text_sha256 == text_sha256 and document.parsed_at
    [entry] = await entries(orgs, "knowledge.document.parse")
    assert (entry.refs["ocr_pages"], entry.refs["ocr_model"]) == ("1", MODEL)
    assert entry.refs["ocr_prompt"] == "1" and entry.outputs_sha256 == text_sha256
    [call] = await entries(orgs, "model.call")
    assert call.actor == f"user:{document.added_by}"

    [sent] = fake.posts
    body = json.loads(sent.content)
    assert (body["model"], body["max_tokens"]) == (MODEL, 4096)
    [message] = body["messages"]
    [_, picture] = message["content"]
    png = base64.b64decode(picture["image_url"]["url"].removeprefix("data:image/png;base64,"))
    assert max(int.from_bytes(png[16:20]), int.from_bytes(png[20:24])) == 300


async def test_twelve_pages_take_three_jobs(orgs: Orgs, storage: Storage) -> None:
    added = await upload(orgs, storage, [None] * 12)
    fake = FakeModel(*[answer(f"Page {number}") for number in range(1, 13)])
    await work(orgs, storage, OcrSetup(gateway(fake), MODEL))

    jobs = sorted(job.key or "" for job in await rows(orgs, Job) if job.kind == "knowledge.ocr")
    assert jobs == sorted(f"knowledge.ocr:{added.id}:{first}" for first in (1, 6, 11))
    assert [text for _, _, text in await pages_of(orgs)] == [f"Page {n}" for n in range(1, 13)]
    [document] = await rows(orgs, Document)
    assert (document.state, document.ocr_pages) == ("parsed", 12)
    assert len(await entries(orgs, "model.call")) == 12
    assert len(await entries(orgs, "knowledge.document.parse")) == 1


async def test_pages_with_nothing_on_them_leave_no_text(orgs: Orgs, storage: Storage) -> None:
    await upload(orgs, storage, [None, None])
    await work(orgs, storage, OcrSetup(gateway(FakeModel(answer(""), answer("  "))), MODEL))

    assert await pages_of(orgs) == [(1, "ocr", ""), (2, "ocr", "")]
    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code, document.ocr_pages) == ("failed", "no_text", 2)


async def test_a_retried_job_asks_only_for_pages_not_yet_read(orgs: Orgs, storage: Storage) -> None:
    await upload(orgs, storage, [None, None])
    busy = [httpx.Response(503, headers={"Retry-After": "0"}) for _ in range(3)]
    fake = FakeModel(answer("one"), *busy, answer("two"))
    ocr = OcrSetup(gateway(fake), MODEL)
    await work(orgs, storage, ocr)
    assert await pages_of(orgs) == [(1, "ocr", "one"), (2, "pending", "")]

    async with orgs[0].org_session(orgs[1]) as session:  # don't wait for the back-off
        await session.execute(update(Job).where(Job.state == "queued").values(run_at=now()))
    await work(orgs, storage, ocr)

    assert await pages_of(orgs) == [(1, "ocr", "one"), (2, "ocr", "two")]
    assert len(fake.posts) == 5  # page 1 once, page 2 three times busy and then answered


def refusal(status: int, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"message": message}})


@pytest.mark.parametrize(
    ("second", "code"),
    [
        (refusal(500, "image input is not supported"), "ocr_refused"),
        (refusal(500, "something broke"), "ocr_failed"),
        (refusal(400, "the request exceeds the available context size"), "ocr_too_large"),
        (answer("half a li", finish="length"), "ocr_cut"),
    ],
    ids=["refused", "failed", "too-large", "cut"],
)
async def test_an_error_no_retry_would_mend_fails_the_document(
    orgs: Orgs, storage: Storage, second: httpx.Response, code: str
) -> None:
    await upload(orgs, storage, [None, None])
    await work(orgs, storage, OcrSetup(gateway(FakeModel(answer("one"), second)), MODEL))

    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code, document.ocr_model) == ("failed", code, MODEL)
    assert document.reason and "page 2" in document.reason.lower()
    # What was read before stays, each answered call with its entry; a cut answer isn't kept.
    assert await pages_of(orgs) == [(1, "ocr", "one"), (2, "pending", "")]
    assert len(await entries(orgs, "model.call")) == (2 if code == "ocr_cut" else 1)
    [entry] = await entries(orgs, "knowledge.document.parse")
    assert (entry.refs["reason_code"], entry.outputs_sha256) == (code, None)
    assert {job.state for job in await rows(orgs, Job)} == {"done"}


async def test_a_model_listed_as_blind_is_never_sent_a_page(orgs: Orgs, storage: Storage) -> None:
    await upload(orgs, storage, [None])
    fake = FakeModel(vision=False)
    await work(orgs, storage, OcrSetup(gateway(fake), MODEL))

    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code) == ("failed", "ocr_refused")
    assert fake.posts == [] and await entries(orgs, "model.call") == []


@pytest.mark.parametrize(
    ("fault", "kept"),
    [("busy", "busy"), ("server-limit", "too long"), ("page-limit", "TimeoutError")],
)
async def test_a_fault_that_may_pass_is_tried_again(
    orgs: Orgs, storage: Storage, fault: str, kept: str
) -> None:
    await upload(orgs, storage, [None])
    busy = [httpx.Response(503, headers={"Retry-After": "0"}) for _ in range(3)]
    fake = FakeModel(*busy) if fault == "busy" else FakeModel(answer("late"), delay=2)
    seconds = {"model_timeout_seconds": 1} if fault == "server-limit" else {}
    page_seconds = 1 if fault == "page-limit" else 120
    await work(orgs, storage, OcrSetup(gateway(fake, **seconds), MODEL), page_seconds)

    [job] = [job for job in await rows(orgs, Job) if job.kind == "knowledge.ocr"]
    assert (job.state, job.attempts) == ("queued", 1)
    assert job.last_error and kept in job.last_error
    [document] = await rows(orgs, Document)
    assert (document.state, document.reason_code) == ("parsing", None)
    assert await entries(orgs, "model.call") == []


@pytest.mark.parametrize("change", ["removed", "no-model", "server-off"])
async def test_a_queued_job_asks_nothing_for_a_removed_document_or_without_a_model(
    orgs: Orgs, storage: Storage, change: str
) -> None:
    await upload(orgs, storage, [None])
    fake = FakeModel()
    ocr = OcrSetup(gateway(fake), MODEL)
    await ingest(orgs, storage, ocr)
    if change == "removed":
        async with orgs[0].org_session(orgs[1]) as session:
            await session.execute(update(Document).values(removed_at=now()))
    off = OcrSetup(gateway(fake, model_server_url=None), MODEL)
    await work(orgs, storage, {"removed": ocr, "no-model": None, "server-off": off}[change])

    assert fake.posts == []
    [document] = await rows(orgs, Document)
    expected = ("parsing", None) if change == "removed" else ("failed", "no_ocr_model")
    assert (document.state, document.reason_code) == expected
    assert {job.state for job in await rows(orgs, Job)} == {"done"}


async def test_only_the_job_the_document_points_at_reads_it(orgs: Orgs, storage: Storage) -> None:
    added = await upload(orgs, storage, [None])
    fake = FakeModel(answer("one"))
    ocr = OcrSetup(gateway(fake), MODEL)
    await ingest(orgs, storage, ocr)
    async with orgs[0].org_session(orgs[1]) as session:
        # The document's own job waits, so only the other one is due.
        later = now() + timedelta(hours=1)
        await session.execute(update(Job).where(Job.kind == OCR).values(run_at=later))
        payload = {"document": str(added.id), "actor": str(added.added_by)}
        other = await enqueue(session, OCR, payload, key="other")
    await work(orgs, storage, ocr)

    [job] = [job for job in await rows(orgs, Job) if job.id == other]
    assert job.state == "done"
    assert fake.posts == []
    assert await pages_of(orgs) == [(1, "pending", "")]
    assert await entries(orgs, "knowledge.document.parse") == []


async def test_the_lease_outlasts_a_batch(orgs: Orgs, storage: Storage) -> None:
    jobs = knowledge_jobs(orgs[0], storage, NoScanner(), Reader(limits()), limits())
    assert jobs[OCR].lease == timedelta(seconds=60 + 5 * 120 + 120)
