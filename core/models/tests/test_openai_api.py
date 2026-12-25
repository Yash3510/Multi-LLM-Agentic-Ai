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
    ModelUnavailable,
    ServerKind,
)
from fource.models.link import Link
from fource.models.openai_api import OpenAICompatible, chat_body
from fource.models.profiles import PROFILES
from fource.models.streams import Ending, Piece

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
ASK = Message(role="user", text="Say hello.")
EVERYTHING = ChatRequest(
    model="chat-model",
    messages=(ASK,),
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
COMMON = {
    "model": "chat-model",
    "messages": [{"role": "user", "content": "Say hello."}],
    "max_tokens": 64,
    "temperature": 0.7,
    "top_p": 0.9,
    "seed": 7,
    "stop": ["\n\n"],
    "stream": True,
    "stream_options": {"include_usage": True},
}
SWITCHES = {"chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none"}


@pytest.mark.parametrize(
    ("kind", "fields", "unapplied"),
    [
        ("llamacpp", {"top_k": 20, "min_p": 0.05, "repeat_penalty": 1.1, **SWITCHES}, ()),
        ("vllm", {"top_k": 20, "min_p": 0.05, "repetition_penalty": 1.1, **SWITCHES}, ()),
        (
            "lmstudio",
            {"top_k": 20, "repeat_penalty": 1.1, "reasoning_effort": "none"},
            ("min_p",),
        ),
        ("generic", {}, ("top_k", "min_p", "repetition_penalty", "thinking")),
    ],
)
def test_each_setting_goes_under_the_name_its_server_applies(
    kind: ServerKind, fields: dict[str, object], unapplied: tuple[str, ...]
) -> None:
    body, missed = chat_body(EVERYTHING, ModelInfo("chat-model"), PROFILES[kind])
    assert body == {**COMMON, **fields}
    assert missed == unapplied
    assert "max_completion_tokens" not in body  # some servers ignore it (Ollama)


def test_thinking_is_switched_off_only_where_the_model_allows_it() -> None:
    stuck = ModelInfo("chat-model", thinking=True, thinking_off=False)  # its list allows "on" only
    body, missed = chat_body(EVERYTHING, stuck, PROFILES["lmstudio"])
    assert "reasoning_effort" not in body and missed == ("min_p", "thinking")
    plain = ModelInfo("chat-model", thinking=False)  # a model that doesn't think: nothing to do
    body, missed = chat_body(EVERYTHING, plain, PROFILES["generic"])
    assert missed == ("top_k", "min_p", "repetition_penalty")


def test_a_setting_left_unset_is_not_sent() -> None:
    asked = ChatRequest(model="chat-model", messages=(ASK,), max_tokens=8)
    body, missed = chat_body(asked, ModelInfo("chat-model"), PROFILES["llamacpp"])
    assert set(body) == {"model", "messages", "max_tokens", "stream", "stream_options"}
    assert missed == ()


def test_images_go_as_data_urls_after_the_text() -> None:
    look = Message(role="user", text="What colour?", images=(Image("image/png", PNG),))
    request = ChatRequest(model="vision-model", messages=(look,), max_tokens=8)
    body, _ = chat_body(request, ModelInfo("vision-model"), PROFILES["vllm"])
    url = "data:image/png;base64," + base64.b64encode(PNG).decode()
    assert body["messages"] == [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "What colour?"},
                {"type": "image_url", "image_url": {"url": url}},
            ],
        }
    ]


def sse(*events: object) -> bytes:
    """A streamed answer: each object as a data event, each string as a line as it is."""
    out = b""
    for event in events:
        if isinstance(event, str):
            out += event.encode() + b"\n"
        else:
            out += b"data: " + json.dumps(event).encode() + b"\n\n"
    return out


def delta(**fields: object) -> dict[str, object]:
    return {"choices": [{"index": 0, "delta": fields, "finish_reason": None}]}


def finished(reason: object) -> dict[str, object]:
    return {"choices": [{"index": 0, "delta": {}, "finish_reason": reason}]}


FINISH = finished("stop")
USAGE: dict[str, object] = {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 5}}
DONE = "data: [DONE]\n"


async def read(body: bytes, kind: ServerKind = "llamacpp") -> list[Piece | Ending]:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=body))
    server = OpenAICompatible(Link("http://models.test/v1", transport=transport), PROFILES[kind])
    request = ChatRequest(model="chat-model", messages=(ASK,), max_tokens=64)
    deadline = anyio.current_time() + 5
    async with server.chat(request, ModelInfo("chat-model"), deadline=deadline) as reply:
        return [event async for event in reply.events]


@pytest.mark.anyio
async def test_a_chat_posts_its_body_to_the_chat_route_and_names_what_it_left_out() -> None:
    sent: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, content=sse(delta(content="Hi."), FINISH, DONE))

    link = Link("http://models.test/v1", transport=httpx.MockTransport(answer))
    server = OpenAICompatible(link, PROFILES["generic"])
    deadline = anyio.current_time() + 5
    async with server.chat(EVERYTHING, ModelInfo("chat-model"), deadline=deadline) as reply:
        assert reply.unapplied == ("top_k", "min_p", "repetition_penalty", "thinking")
    [request] = sent
    assert (request.method, str(request.url)) == ("POST", "http://models.test/v1/chat/completions")
    assert json.loads(request.content) == COMMON


@pytest.mark.anyio
async def test_a_stream_gives_its_pieces_then_how_it_ended() -> None:
    body = sse(
        delta(role="assistant", content=None),  # llama.cpp's first event carries only the role
        delta(reasoning_content="Let me see."),
        ": ping",  # a keep-alive comment
        delta(content="Hel"),
        delta(content="lo."),
        FINISH,
        USAGE,
        DONE,
    )
    assert await read(body) == [
        Piece("", "Let me see."),
        Piece("Hel"),
        Piece("lo."),
        Ending("stop", 12, 5),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("finish", "usage", "ending"),
    [
        ("length", {"prompt_tokens": 9, "completion_tokens": 64}, Ending("length", 9, 64)),
        ("tool_calls", {"prompt_tokens": -1, "completion_tokens": True}, Ending("other")),
        ("stop\u0000", {"prompt_tokens": 2**31, "completion_tokens": "5"}, Ending("other")),
    ],
)
async def test_a_finish_reason_is_4ce_s_word_and_a_count_only_a_whole_number(
    finish: str, usage: dict[str, object], ending: Ending
) -> None:
    counts: dict[str, object] = {"choices": [], "usage": usage}
    body = sse(
        delta(reasoning="Hmm."),  # vLLM's and Ollama's field for the thinking
        finished(finish),
        counts,
        DONE,
    )
    assert await read(body, "vllm") == [Piece("", "Hmm."), ending]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        sse(delta(content="Hel")),  # Ollama's /v1 after its runner died: no finish, no [DONE]
        sse(delta(content="Hello."), FINISH, USAGE),  # no [DONE]
        sse(delta(content="Hello."), USAGE, DONE),  # no finish reason
    ],
)
async def test_an_answer_that_did_not_end_properly_failed(body: bytes) -> None:
    with pytest.raises(ModelFailed) as failed:
        await read(body)
    assert failed.value.reason == "ended"


@pytest.mark.anyio
async def test_an_error_in_the_stream_fails_it_even_before_done() -> None:
    vllm = sse(delta(content="Hel"), {"error": {"message": "engine died", "code": 500}}, DONE)
    with pytest.raises(ModelFailed) as failed:
        await read(vllm, "vllm")
    assert failed.value.reason == "error_event"
    pool = sse(delta(content="Hel"), {"error": {"message": "Context size has been exceeded."}})
    with pytest.raises(ModelUnavailable) as full:
        await read(pool, "llamacpp")
    assert full.value.reason == "pool_full"


@pytest.mark.anyio
async def test_lm_studio_s_error_event_in_a_200_is_its_context_refusal() -> None:
    refusal = (
        "Input does not fit in context length. The input has 31430 tokens, but the context "
        "length only supports 30000 tokens."
    )
    body = b"event: error\ndata: " + json.dumps({"error": {"message": refusal}}).encode() + b"\n\n"
    with pytest.raises(ModelContextExceeded) as refused:
        await read(body, "lmstudio")
    assert (refused.value.prompt_tokens, refused.value.context_tokens) == (31430, 30000)
