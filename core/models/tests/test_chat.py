import hashlib
import json

import httpx

from fource.models import ChatRequest, Gateway, Message, ServerKind, chat_inputs
from fource.models.link import Link

BASE = "http://models.test:8080/v1"
KEY = "model-key-value"
PROMPT = "a private prompt"
ANSWER = "A private answer."
REQUEST = ChatRequest(model="chat-model", messages=(Message("user", PROMPT),), max_tokens=64)


def test_the_request_hash_covers_what_was_set_and_nothing_else() -> None:
    plain = ChatRequest(model="chat-model", messages=(Message("user", PROMPT),), max_tokens=64)
    assert chat_inputs(plain) == chat_inputs(REQUEST)
    form: dict[str, object] = {
        "model": "chat-model",
        "messages": [{"role": "user", "text": PROMPT, "images": []}],
        "max_tokens": 64,
        "allow_thinking": True,
    }
    canonical = json.dumps(form, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert chat_inputs(plain) == hashlib.sha256(canonical.encode()).hexdigest()
    warmer = ChatRequest(
        model="chat-model", messages=plain.messages, max_tokens=64, temperature=0.5
    )
    assert chat_inputs(warmer) != chat_inputs(plain)


# Each kind's lists, in the shapes the adapters' own tests replay; ids are neutral.
LISTS: dict[ServerKind, dict[str, object]] = {
    "llamacpp": {
        "/v1/models": {"models": [], "data": [{"id": "chat-model", "meta": {"n_ctx": 4096}}]},
        "/props": {"modalities": {"vision": False}},
    },
    "vllm": {"/v1/models": {"data": [{"id": "chat-model", "max_model_len": 4096}]}},
    "lmstudio": {
        "/v1/models": {"data": [{"id": "chat-model"}]},
        "/api/v1/models": {
            "models": [
                {
                    "type": "llm",
                    "key": "chat-model",
                    "loaded_instances": [{"id": "chat-model", "config": {"context_length": 4096}}],
                    "capabilities": {"vision": True},
                }
            ]
        },
    },
    "generic": {"/v1/models": {"data": [{"id": "chat-model", "max_model_len": 4096}]}},
    "ollama": {
        "/api/tags": {
            "models": [
                {"name": "chat-model:latest", "capabilities": ["completion", "thinking"]},
                {"name": "vision-model:latest", "capabilities": ["completion", "vision"]},
                {"name": "embed-model:latest", "capabilities": ["embedding"]},
                {"name": "big-model:cloud", "capabilities": ["completion"]},
            ]
        },
        "/api/ps": {"models": [{"name": "chat-model:latest", "context_length": 4096}]},
    },
}


def answer(
    kind: ServerKind,
    text: str = ANSWER,
    thinking: str = "",
    *,
    finish: object = "stop",
    usage: tuple[int, int] | None = (12, 4),
) -> httpx.Response:
    """A streamed answer as `kind`'s server sends it: thinking, then text, then the end."""
    if kind == "ollama":
        lines: list[object] = [
            {"message": {"role": "assistant", "thinking": thinking, "content": ""}}
        ]
        lines.append({"message": {"role": "assistant", "content": text}, "done": False})
        done: dict[str, object] = {"message": {"content": ""}, "done": True, "done_reason": finish}
        if usage is not None:
            done |= {"prompt_eval_count": usage[0], "eval_count": usage[1]}
        lines.append(done)
        return httpx.Response(200, content=b"".join(json.dumps(x).encode() + b"\n" for x in lines))
    field = "reasoning" if kind == "vllm" else "reasoning_content"
    events: list[object] = [
        {"choices": [{"delta": {field: thinking}}]},
        {"choices": [{"delta": {"content": text}}]},
        {"choices": [{"delta": {}, "finish_reason": finish}]},
    ]
    if usage is not None:
        events.append(
            {"choices": [], "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1]}}
        )
    body = b"".join(b"data: " + json.dumps(event).encode() + b"\n\n" for event in events)
    return httpx.Response(200, content=body + b"data: [DONE]\n\n")


class Fake:
    """A model server of one kind: its lists for GETs, and the next scripted answer for each
    POST; every request is kept."""

    def __init__(self, kind: ServerKind, *answers: httpx.Response) -> None:
        self.kind: ServerKind = kind
        self.answers = list(answers)
        self.lists = dict(LISTS[kind])
        self.requests = list[httpx.Request]()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "GET":
            if request.url.path not in self.lists:
                return httpx.Response(404, text="404 page not found")
            return httpx.Response(200, json=self.lists[request.url.path])
        return self.answers.pop(0)

    @property
    def posts(self) -> list[httpx.Request]:
        return [request for request in self.requests if request.method == "POST"]

    def gateway(self, *, timeout: float = 5.0, concurrency: int = 4) -> Gateway:
        link = Link(BASE, api_key=KEY, transport=httpx.MockTransport(self), pause=0.01)
        return Gateway(link, kind=self.kind, timeout=timeout, concurrency=concurrency)
