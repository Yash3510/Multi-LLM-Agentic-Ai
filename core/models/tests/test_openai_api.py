import base64

import pytest

from fource.models import ChatRequest, Image, Message, ModelInfo, ServerKind
from fource.models.openai_api import chat_body
from fource.models.profiles import PROFILES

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
