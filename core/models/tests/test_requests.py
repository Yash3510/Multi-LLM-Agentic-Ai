from dataclasses import replace

import pytest

from fource.models import (
    ChatRequest,
    EmbedRequest,
    Message,
    looks_like_a_path,
)

PROMPT = "a private prompt"
PNG = b"\x89PNG\r\n\x1a\n-private-pixels"
GOOD = ChatRequest(model="lab/chat-model-1", messages=(Message("user", PROMPT),), max_tokens=64)


def test_a_request_within_every_limit_is_kept() -> None:
    request = replace(
        GOOD,
        temperature=0.0,
        top_p=1.0,
        top_k=1,
        min_p=0.0,
        repetition_penalty=2.0,
        seed=2**31 - 1,
        stop=("a", "b", "c", "d"),
        allow_thinking=False,
    )
    assert request.max_tokens == 64 and request.top_k == 1
    assert EmbedRequest("embed-model:latest", ("one", "two")).texts == ("one", "two")


@pytest.mark.parametrize(
    "change",
    [
        {"model": ""},
        {"model": " lab/chat-model-1"},
        {"model": "m" * 201},
        {"model": "lab\nchat"},
        {"model": "/models/chat-model-1.gguf"},
        {"model": "models/chat-model-1.GGUF"},
        {"model": "C:/models/chat-model-1"},
        {"model": "models\\chat-model-1"},
        {"model": "~/chat-model-1"},
        {"model": "./chat-model-1"},
        {"messages": ()},
        {"max_tokens": 0},
        {"max_tokens": 2**31},
        {"max_tokens": True},
        {"temperature": -0.1},
        {"temperature": 2.1},
        {"temperature": float("nan")},
        {"temperature": True},
        {"top_p": 0.0},
        {"top_p": 1.1},
        {"top_k": 0},
        {"min_p": -0.1},
        {"min_p": 1.1},
        {"repetition_penalty": 0.0},
        {"repetition_penalty": 2.1},
        {"seed": -1},
        {"seed": 2**31},
        {"stop": ("a", "b", "c", "d", "e")},
        {"stop": ("",)},
    ],
)
def test_a_setting_servers_would_treat_differently_is_refused(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(GOOD, **change)


def test_a_refused_top_k_is_told_both_ends_of_its_range() -> None:
    with pytest.raises(ValueError, match="top_k is 1 to 2147483647"):
        replace(GOOD, top_k=2**31)


@pytest.mark.parametrize(
    ("model", "texts"),
    [
        ("embed-model", ()),
        ("embed-model", ("x",) * 2049),
        ("embed-model", ("one", "")),
        ("embed-model", ("one", " \n\t")),
        ("/models/embed-model.gguf", ("one",)),
    ],
)
def test_an_embedding_request_has_1_to_2048_texts_none_blank(
    model: str, texts: tuple[str, ...]
) -> None:
    with pytest.raises(ValueError):
        EmbedRequest(model, texts)


def test_a_path_is_told_from_a_model_name() -> None:
    names = ["lab/chat-model-1", "embed-model:latest", "hub.test/lab/model-gguf:q8", "a:b"]
    paths = ["/m/x", "\\m\\x", "~/x", "./x", "../x", "C:/x", "D:\\x", "a/b.gguf", "x\\y"]
    assert [looks_like_a_path(name) for name in names] == [False] * len(names)
    assert [looks_like_a_path(path) for path in paths] == [True] * len(paths)
