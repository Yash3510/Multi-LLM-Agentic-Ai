import hashlib
import json
import logging
import math
import uuid
from collections.abc import Callable

import anyio
import httpx
import pytest

from fource.db import Database
from fource.ledger import Entry, read_entries
from fource.models import (
    EmbedRequest,
    Gateway,
    ModelFailed,
    ModelTimeout,
    ModelUnsupported,
    ServerKind,
    Usage,
    embed_inputs,
    vectors_sha256,
)
from fource.models.link import Link

pytestmark = pytest.mark.anyio
BASE = "http://models.test:8080/v1"
ACTOR = "user:0190a0b1-0000-7000-8000-00000000000a"
TEXTS = tuple(f"a private text {number}" for number in range(70))
# Each kind's list with an embedding model of length 2 where the server says so, and a chat model.
LISTS: dict[ServerKind, dict[str, object]] = {
    "llamacpp": {
        "/v1/models": {"models": [], "data": [{"id": "embed-model", "meta": {"n_embd": 2}}]},
        "/props": {"modalities": {"vision": False}},
    },
    "lmstudio": {
        "/v1/models": {"data": [{"id": "embed-model"}, {"id": "chat-model"}]},
        "/api/v1/models": {
            "models": [
                {"type": "embedding", "key": "embed-model", "loaded_instances": []},
                {"type": "llm", "key": "chat-model", "loaded_instances": []},
            ]
        },
    },
    "ollama": {
        "/api/tags": {
            "models": [
                {
                    "name": "embed-model:latest",
                    "capabilities": ["embedding"],
                    "details": {"embedding_length": 2},
                },
                {"name": "chat-model:latest", "capabilities": ["completion"]},
            ]
        },
        "/api/ps": {"models": []},
    },
}


def numbered(text: str) -> list[float]:
    """A vector that tells the texts apart: [n + 1, 1] for the n-th."""
    return [float(text.rsplit(" ", 1)[-1]) + 1, 1.0]


class Fake:
    """A server of one kind: its lists for GETs; each POST embeds its texts with `vector` and
    reports one prompt token per text (`counts` False: zero, as LM Studio reports)."""

    def __init__(
        self,
        kind: ServerKind,
        vector: Callable[[str], list[float]] = numbered,
        *,
        counts: bool = True,
    ) -> None:
        self.kind: ServerKind = kind
        self.vector, self.counts = vector, counts
        self.requests = list[httpx.Request]()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "GET":
            lists = LISTS[self.kind]
            if request.url.path not in lists:
                return httpx.Response(404, text="404 page not found")
            return httpx.Response(200, json=lists[request.url.path])
        texts: list[str] = json.loads(request.read())["input"]
        vectors = [self.vector(text) for text in texts]
        used = len(texts) if self.counts else 0
        if self.kind == "ollama":  # no index: in the order of the texts
            return httpx.Response(200, json={"embeddings": vectors, "prompt_eval_count": used})
        rows = [{"index": n, "embedding": vector} for n, vector in enumerate(vectors)]
        usage = {"prompt_tokens": used, "total_tokens": used}
        return httpx.Response(200, json={"data": rows[::-1], "usage": usage})  # out of order

    @property
    def batches(self) -> list[int]:
        posts = [request for request in self.requests if request.method == "POST"]
        return [len(json.loads(request.read())["input"]) for request in posts]

    def gateway(self) -> Gateway:
        link = Link(BASE, transport=httpx.MockTransport(self), pause=0.01)
        return Gateway(link, kind=self.kind, timeout=5.0)


async def entries(database: Database, org: uuid.UUID) -> list[Entry]:
    async with database.org_session(org) as session:
        return [entry async for entry in read_entries(session)]


def test_the_hashes_are_of_the_request_and_the_vectors_in_canonical_json() -> None:
    request = EmbedRequest(model="embed-model", texts=("caf\u00e9", "two"))
    inputs = '{"model":"embed-model","texts":["caf\u00e9","two"]}'.encode()
    assert embed_inputs(request) == hashlib.sha256(inputs).hexdigest()
    outputs = b'{"vectors":[[0.6,0.8],[0.0,1.0]]}'
    assert vectors_sha256(((0.6, 0.8), (0.0, 1.0))) == hashlib.sha256(outputs).hexdigest()


@pytest.mark.parametrize("kind", ["llamacpp", "ollama"])
async def test_texts_go_in_batches_of_32_and_come_back_in_order_at_unit_length(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind
) -> None:
    database, first, _ = orgs
    fake = Fake(kind)
    request = EmbedRequest(model="embed-model", texts=TEXTS)
    async with database.org_session(first) as session:
        result = await fake.gateway().embed(session, request, actor=ACTOR)
    assert fake.batches == [32, 32, 6]
    for number, (x, y) in enumerate(result.vectors):
        scale = math.hypot(number + 1, 1)
        assert math.isclose(x, (number + 1) / scale) and math.isclose(y, 1 / scale)
    assert result.usage == Usage(70, 0, True)
    (entry,) = await entries(database, first)
    assert (entry.inputs_sha256, entry.outputs_sha256) == (
        embed_inputs(request),
        vectors_sha256(result.vectors),
    )
    refs = dict(entry.refs)
    assert refs.pop("duration_ms").isdigit()
    assert refs == {
        "operation": "embed",
        "model": "embed-model",
        "server_kind": kind,
        "inputs": "70",
        "prompt_tokens": "70",
        "usage": "reported",
    }


async def test_zero_counts_are_no_report_and_are_estimated(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    request = EmbedRequest(model="embed-model", texts=TEXTS[:3])
    async with database.org_session(first) as session:
        result = await Fake("lmstudio", counts=False).gateway().embed(session, request, actor=ACTOR)
    size = sum(len(text.encode()) for text in request.texts)
    assert result.usage == Usage(math.ceil(size / 4), 0, False)


def two_lengths(text: str) -> list[float]:
    return [1.0] * (2 if text.endswith(" 0") else 3)


def not_the_listed_length(text: str) -> list[float]:
    return [1.0, 1.0, 1.0]


def zero(text: str) -> list[float]:
    return [0.0, 0.0]  # no direction at all


@pytest.mark.parametrize(
    ("kind", "vector"),
    [("lmstudio", two_lengths), ("llamacpp", not_the_listed_length), ("ollama", zero)],
)
async def test_vectors_that_cannot_be_trusted_are_refused(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
    kind: ServerKind,
    vector: Callable[[str], list[float]],
) -> None:
    database, first, _ = orgs
    request = EmbedRequest(model="embed-model", texts=TEXTS[:2])
    async with database.org_session(first) as session:
        with pytest.raises(ModelFailed) as refused:
            await Fake(kind, vector).gateway().embed(session, request, actor=ACTOR)
    assert refused.value.reason == "unreadable"
    assert await entries(database, first) == []


@pytest.mark.parametrize("kind", ["ollama", "lmstudio"])
async def test_a_model_its_list_says_gives_no_embeddings_is_refused_before_sending(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind
) -> None:
    database, first, _ = orgs
    fake = Fake(kind)
    request = EmbedRequest(model="chat-model", texts=TEXTS[:1])
    async with database.org_session(first) as session:
        with pytest.raises(ModelUnsupported) as refused:
            await fake.gateway().embed(session, request, actor=ACTOR)
    assert (refused.value.reason, fake.batches) == ("no_embeddings", [])


class Slow(Fake):
    """A llama.cpp server that takes `delay` seconds over each batch, noting the most batches it
    held at once."""

    def __init__(self, delay: float) -> None:
        super().__init__("llamacpp")
        self.delay, self.held, self.most = delay, 0, 0

    async def serve(self, request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            self.held += 1
            self.most = max(self.most, self.held)
            await anyio.sleep(self.delay)
            self.held -= 1
        return self(request)

    def limited(self, timeout: float, concurrency: int = 4) -> Gateway:
        link = Link(BASE, transport=httpx.MockTransport(self.serve))
        return Gateway(link, kind=self.kind, timeout=timeout, concurrency=concurrency)


async def test_each_batch_has_the_time_limit_to_itself(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    request = EmbedRequest(model="embed-model", texts=TEXTS)
    async with database.org_session(first) as session:  # three batches, 1.5 s in all
        result = await Slow(0.5).limited(1.0).embed(session, request, actor=ACTOR)
    assert len(result.vectors) == 70


async def test_a_batch_later_than_the_limit_ends_the_call(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    request = EmbedRequest(model="embed-model", texts=TEXTS[:2])
    async with database.org_session(first) as session:
        with pytest.raises(ModelTimeout):
            await Slow(5.0).limited(0.3).embed(session, request, actor=ACTOR)
    assert await entries(database, first) == []


async def test_a_batch_waits_for_a_free_request_and_the_wait_counts(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    slow = Slow(0.7)
    gateway = slow.limited(1.0, concurrency=1)
    request = EmbedRequest(model="embed-model", texts=TEXTS[:1])
    outcomes: list[str] = []

    async def call() -> None:
        async with database.org_session(first) as session:
            try:
                await gateway.embed(session, request, actor=ACTOR)
                outcomes.append("ok")
            except ModelTimeout:  # 0.7 s waiting and 0.7 s of its own
                outcomes.append("timeout")

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(call)
        tasks.start_soon(call)
    assert (sorted(outcomes), slow.most) == (["ok", "timeout"], 1)


async def test_one_batch_without_a_count_leaves_the_whole_call_estimated(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    counted, silent = Fake("llamacpp"), Fake("llamacpp", counts=False)

    def serve(request: httpx.Request) -> httpx.Response:
        last = request.method == "POST" and len(json.loads(request.read())["input"]) < 32
        return (silent if last else counted)(request)

    link = Link(BASE, transport=httpx.MockTransport(serve))
    request = EmbedRequest(model="embed-model", texts=TEXTS)
    async with database.org_session(first) as session:
        result = await Gateway(link, kind="llamacpp").embed(session, request, actor=ACTOR)
    size = sum(len(text.encode()) for text in TEXTS)
    assert result.usage == Usage(math.ceil(size / 4), 0, False)


async def test_a_404_for_a_model_still_listed_is_a_failed_call(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("lmstudio")

    def serve(request: httpx.Request) -> httpx.Response:
        return fake(request) if request.method == "GET" else httpx.Response(404, text="oops")

    link = Link(BASE, transport=httpx.MockTransport(serve))
    request = EmbedRequest(model="embed-model", texts=TEXTS[:1])
    async with database.org_session(first) as session:
        with pytest.raises(ModelFailed) as refused:
            await Gateway(link, kind="lmstudio").embed(session, request, actor=ACTOR)
    assert refused.value.reason == "failed"


async def test_each_call_writes_one_line_without_a_text(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], caplog: pytest.LogCaptureFixture
) -> None:
    database, first, _ = orgs
    caplog.set_level(logging.INFO, logger="fource.models")
    request = EmbedRequest(model="embed-model", texts=TEXTS[:2])
    async with database.org_session(first) as session:
        await Fake("llamacpp").gateway().embed(session, request, actor=ACTOR)
        with pytest.raises(ModelFailed):
            await Fake("llamacpp", zero).gateway().embed(session, request, actor=ACTOR)
    ok, failed = [r.getMessage() for r in caplog.records if r.name == "fource.models"]
    assert ok.startswith("model call embed embed-model on llamacpp: ok in ")
    assert failed.startswith(
        "model call embed embed-model on llamacpp: model_failed (unreadable) in "
    )
    assert "private" not in caplog.text


@pytest.mark.parametrize("size", [1e-200, 3e153])
async def test_very_small_or_large_numbers_still_give_a_unit_vector(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], size: float
) -> None:
    """Their squares are 0, or add up past a float's range; the vector still has a direction."""
    database, first, _ = orgs
    fake = Fake("lmstudio", lambda text: [3 * size, 4 * size])
    request = EmbedRequest(model="embed-model", texts=TEXTS[:1])
    async with database.org_session(first) as session:
        result = await fake.gateway().embed(session, request, actor=ACTOR)
    ((x, y),) = result.vectors
    assert math.isclose(x, 0.6) and math.isclose(y, 0.8)


@pytest.mark.parametrize("vector", [[1.7e308, 1.7e308], [5e-324, 1e-323]])
async def test_a_vector_whose_length_a_float_cannot_hold_is_refused(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], vector: list[float]
) -> None:
    """Too long is infinity; below the normal floats it is rounded too coarsely to divide by."""
    database, first, _ = orgs
    fake = Fake("lmstudio", lambda text: vector)
    request = EmbedRequest(model="embed-model", texts=TEXTS[:1])
    async with database.org_session(first) as session:
        with pytest.raises(ModelFailed):
            await fake.gateway().embed(session, request, actor=ACTOR)
