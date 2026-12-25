import base64

import anyio
import httpx
import pytest

from fource.models import ChatRequest, Image, Message, ModelInfo
from fource.models.link import Link
from fource.models.ollama_api import OllamaNative, chat_body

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
