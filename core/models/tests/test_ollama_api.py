import base64
import json

import anyio
import httpx
import pytest

from fource.models import (
    ChatRequest,
    Image,
    Message,
    ModelContextExceeded,
    ModelFailed,
    ModelInfo,
)
from fource.models.link import Link
from fource.models.ollama_api import OllamaNative, chat_body, remote
from fource.models.streams import Ending, Piece

pytestmark = pytest.mark.anyio
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
ASK = Message(role="user", text="Say hello.")
# The list shapes Ollama sends (facts L2.a, L2.b; api/types.go 932-955); ids are neutral.
TAGS = {
    "models": [
        {
            "name": "chat-model:latest",
            "details": {"context_length": 40960, "embedding_length": 1024},
            "capabilities": ["completion", "tools", "thinking"],
        },
        {
            "name": "embed-model:latest",
            "details": {"embedding_length": 384},
            "capabilities": ["embedding"],
        },
        {"name": "vision-model:latest", "capabilities": ["completion", "vision"]},
        {
            "name": "big-model:120b-cloud",
            "remote_model": "big-model",
            "remote_host": "https://elsewhere.test",
        },
        {"name": "far-model:latest", "remote_host": "https://elsewhere.test"},
        {"name": "other-model:cloud", "capabilities": ["completion"]},
        {"name": "huge-model:70b-cloud", "capabilities": ["completion"]},
    ]
}
PS = {"models": [{"name": "chat-model:latest", "context_length": 4096, "size_vram": 0}]}


def ollama(handler: httpx.MockTransport) -> OllamaNative:
    return OllamaNative(Link("http://models.test:11434/v1", transport=handler))


def lists(request: httpx.Request) -> httpx.Response:
    routes = {"/api/tags": TAGS, "/api/ps": PS}
    if request.url.path not in routes:
        return httpx.Response(404, text="404 page not found")
    return httpx.Response(200, json=routes[request.url.path])


async def test_the_list_holds_capabilities_and_a_loaded_model_s_context() -> None:
    found = await ollama(httpx.MockTransport(lists)).catalogue(deadline=anyio.current_time() + 5)
    assert found.models == (
        ModelInfo(
            "chat-model:latest",
            context_tokens=4096,  # what /api/ps says a request gets, not the trained 40960
            embedding_length=1024,
            vision=False,
            embedding=False,
            thinking=True,
            loaded=True,
        ),
        ModelInfo(
            "embed-model:latest",
            embedding_length=384,
            vision=False,
            embedding=True,
            thinking=False,
            loaded=False,
        ),
        ModelInfo(
            "vision-model:latest", vision=True, embedding=False, thinking=False, loaded=False
        ),
    )
    # Ollama would send these to another host: listed apart, to be refused before sending.
    assert found.remote == {
        "big-model:120b-cloud",
        "far-model:latest",
        "other-model:cloud",
        "huge-model:70b-cloud",
    }


@pytest.mark.parametrize(
    ("model", "listed"),
    [
        ("chat-model", "chat-model:latest"),
        ("chat-model:7b", "chat-model:7b"),
        ("registry.test:5000/lab/chat-model", "registry.test:5000/lab/chat-model:latest"),
        ("hf.co/lab/chat-model:Q8_0", "hf.co/lab/chat-model:Q8_0"),
    ],
)
def test_an_id_without_a_tag_is_listed_as_latest(model: str, listed: str) -> None:
    assert ollama(httpx.MockTransport(lists)).listed_as(model) == listed


@pytest.mark.parametrize(
    ("row", "away"),
    [
        ({"name": "chat-model:latest", "remote_model": "big-model"}, True),
        ({"name": "chat-model:7B-Cloud"}, True),
        ({"name": "cloud"}, False),  # no tag: a model that happens to be called cloud
        ({"name": "registry.test:5000/lab/chat-model-cloud"}, False),  # a port, not a tag
    ],
)
def test_only_a_remote_field_or_a_cloud_tag_means_another_host(
    row: dict[str, object], away: bool
) -> None:
    assert remote(row) is away


async def test_an_odd_list_is_read_for_what_it_says_or_fails() -> None:
    def served(models: object, status: int = 200) -> OllamaNative:
        def reply(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(status, json={"models": models})
            return httpx.Response(200, json={"models": None})  # nothing loaded

        return ollama(httpx.MockTransport(reply))

    deadline = anyio.current_time() + 5
    assert (await served(None).catalogue(deadline=deadline)).models == ()  # nothing pulled
    rows = [{"model": "no-name"}, {"name": "bare:latest"}]
    assert (await served(rows).catalogue(deadline=deadline)).models == (
        ModelInfo("bare:latest", vision=False, embedding=False, thinking=False, loaded=False),
    )
    for server, reason in ((served("none"), "unreadable"), (served([], 404), "failed")):
        with pytest.raises(ModelFailed) as failed:
            await server.catalogue(deadline=deadline)
        assert failed.value.reason == reason


def test_every_setting_goes_in_options_with_truncate_off() -> None:
    request = ChatRequest(
        model="chat-model",
        messages=(Message(role="user", text="What colour?", images=(Image("image/png", PNG),)),),
        max_tokens=64,
        temperature=0.7,
        top_p=0.9,
        top_k=20,
        min_p=0.05,
        repetition_penalty=1.1,
        seed=7,
        stop=("\n\n",),
        allow_thinking=False,
    )
    body, unapplied = chat_body(request, ModelInfo("chat-model:latest", thinking=True))
    assert body == {
        "model": "chat-model",
        "messages": [
            {"role": "user", "content": "What colour?", "images": [base64.b64encode(PNG).decode()]}
        ],
        "stream": True,
        "truncate": False,
        "options": {
            "num_predict": 64,
            "temperature": 0.7,
            "top_p": 0.9,
            "seed": 7,
            "stop": ["\n\n"],
            "top_k": 20,
            "min_p": 0.05,
            "repeat_penalty": 1.1,
        },
        "think": False,
    }
    assert unapplied == ()  # no shift, num_ctx or keep_alive: they would reload the model
    body, _ = chat_body(request, ModelInfo("plain-model:latest", thinking=False))
    assert "think" not in body


def ndjson(*lines: dict[str, object]) -> bytes:
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)


def said(**message: object) -> dict[str, object]:
    return {"model": "chat-model", "message": {"role": "assistant", **message}, "done": False}


DONE: dict[str, object] = {
    "model": "chat-model",
    "message": {"role": "assistant", "content": ""},
    "done": True,
    "done_reason": "stop",
    "load_duration": 1200000,
    "prompt_eval_count": 12,
    "eval_count": 5,
}


async def read(answer: httpx.Response) -> list[Piece | Ending]:
    sent = list[httpx.Request]()

    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return answer

    request = ChatRequest(model="chat-model", messages=(ASK,), max_tokens=64)
    adapter = ollama(httpx.MockTransport(reply))
    deadline = anyio.current_time() + 5
    async with adapter.chat(request, ModelInfo("chat-model:latest"), deadline=deadline) as got:
        events = [event async for event in got.events]
    assert str(sent[0].url) == "http://models.test:11434/api/chat"
    return events


async def test_an_answer_is_read_line_by_line_to_its_done_line() -> None:
    body = ndjson(said(content="", thinking="Let me see."), said(content="Hello."), DONE)
    assert await read(httpx.Response(200, content=body)) == [
        Piece("", "Let me see."),
        Piece("Hello."),
        Ending("stop", 12, 5),
    ]
    loading = ndjson({**DONE, "done_reason": "load", "prompt_eval_count": None})
    assert await read(httpx.Response(200, content=loading)) == [Ending("other", None, 5)]


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (
            ndjson(
                said(content="Hel"),
                {"error": "an error was encountered while running the model: unexpected EOF"},
            ),
            "error_event",
        ),
        (ndjson(said(content="Hel")), "ended"),
    ],
)
async def test_an_error_line_or_no_done_line_fails_the_answer(body: bytes, reason: str) -> None:
    with pytest.raises(ModelFailed) as failed:
        await read(httpx.Response(200, content=body))
    assert failed.value.reason == reason


async def test_an_over_long_prompt_is_refused_with_its_counts() -> None:
    too_long = (
        "request (5252 tokens) exceeds the available context size (512 tokens), try increasing it"
    )
    with pytest.raises(ModelContextExceeded) as refused:
        await read(httpx.Response(400, json={"error": too_long}))
    assert (refused.value.prompt_tokens, refused.value.context_tokens) == (5252, 512)


async def embedded(answer: httpx.Response) -> tuple[list[tuple[float, ...]], int | None]:
    sent = list[bytes]()

    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(request.read())
        return answer

    texts = ("one", "two")
    found = await ollama(httpx.MockTransport(reply)).embed(
        "embed-model", texts, deadline=anyio.current_time() + 5
    )
    assert json.loads(sent[0]) == {
        "model": "embed-model",
        "input": ["one", "two"],
        "truncate": False,
    }
    return found


async def test_embeddings_come_in_order_without_an_index() -> None:
    # /api/embed's answer (facts L2.g): the vectors in the order of the texts, no index.
    answer = {"model": "embed-model", "embeddings": [[1, 0], [0.0, 1.0]], "prompt_eval_count": 4}
    assert await embedded(httpx.Response(200, json=answer)) == ([(1.0, 0.0), (0.0, 1.0)], 4)
    with pytest.raises(ModelFailed) as short:
        await embedded(httpx.Response(200, json={**answer, "embeddings": [[1.0, 0.0]]}))
    assert short.value.reason == "unreadable"
    over = httpx.Response(413, json={"error": "the input length exceeds the context length"})
    with pytest.raises(ModelContextExceeded):
        await embedded(over)
