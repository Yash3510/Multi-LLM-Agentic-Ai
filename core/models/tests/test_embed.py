import json
import math
import uuid
from collections.abc import Callable

import httpx
import pytest

from fource.db import Database
from fource.ledger import Entry, read_entries
from fource.models import (
    EmbedRequest,
    Gateway,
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
