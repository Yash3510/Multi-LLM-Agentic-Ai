"""The gateway against a real model server, run by hand only (`just test-modelserver`), never in
`just check` or CI. The server and the model ids come from the environment, so no model id is in
a tracked file: FOURCE_TEST_MODEL_URL (with FOURCE_TEST_MODEL_KEY when the server wants a key),
FOURCE_TEST_MODEL_CHAT (a model that reads text only), FOURCE_TEST_MODEL_EMBED and
FOURCE_TEST_MODEL_VISION. Each test is named for the model it needs, so `-k chat`, `-k embed`
and `-k vision` select one server's share, and `-k ollama` the check only Ollama needs; a
selected test whose server or model is missing fails, it never skips."""

import math
import os
import struct
import uuid
import zlib
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import cast

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import Database
from fource.models import (
    ChatRequest,
    EmbedRequest,
    Gateway,
    Image,
    Message,
    ModelContextExceeded,
    ModelUnsupported,
)
from fource.models.link import Link
from fource.models.profiles import PROFILES

pytestmark = [pytest.mark.anyio, pytest.mark.modelserver]
ACTOR = "user:0190a0b1-0000-7000-8000-00000000000a"
# A small CPU writes a few tokens a second and loads a model in minutes: a wide limit.
TIMEOUT = 900.0
SENTENCE = "The quick brown fox jumps over the lazy dog near the bank of the river. "
Orgs = tuple[Database, uuid.UUID, uuid.UUID]


def needed(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        pytest.fail(f"{name} is not set: these tests need a model server and its models")
    return value


@pytest.fixture
async def gateway() -> AsyncIterator[Gateway]:
    key = os.environ.get("FOURCE_TEST_MODEL_KEY") or None
    gateway = Gateway(Link(needed("FOURCE_TEST_MODEL_URL"), api_key=key), timeout=TIMEOUT)
    yield gateway
    await gateway.close()


def ask(model: str, text: str, max_tokens: int = 32, *images: Image) -> ChatRequest:
    return ChatRequest(
        model=model, messages=(Message("user", text, images),), max_tokens=max_tokens
    )


def png(side: int = 64) -> bytes:
    """A solid red square as a PNG, built here so the tests need no image file."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)
    rows = (b"\x00" + bytes((220, 20, 20)) * side) * side
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def listed(model: str, ids: list[str]) -> bool:
    return model in ids or f"{model}:latest" in ids  # Ollama lists a bare name as :latest


async def context_of(gateway: Gateway, session: AsyncSession, model: str) -> int:
    """The context a request gets. Ollama and llama.cpp's router report it only for a loaded
    model, so the model is asked once first when the list doesn't say."""
    for attempt in range(2):
        for info in await gateway.models():
            if listed(model, [info.id]) and info.context_tokens is not None:
                return info.context_tokens
        if attempt == 0:
            await gateway.complete(session, ask(model, "Hi", 1), actor=ACTOR)
    pytest.fail("the server reports no context for the chat model")


async def test_chat_the_kind_is_found_and_the_model_listed(gateway: Gateway) -> None:
    chat = needed("FOURCE_TEST_MODEL_CHAT")
    served = await gateway.models()
    assert gateway.kind is not None
    assert listed(chat, [info.id for info in served])


async def test_chat_a_short_answer_with_thinking_off_and_on(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    chat = needed("FOURCE_TEST_MODEL_CHAT")
    quiet = replace(ask(chat, "Name a colour. One word.", 64), allow_thinking=False)
    async with database.org_session(first) as session:
        off = await gateway.complete(session, quiet, actor=ACTOR)
        on = await gateway.complete(session, replace(quiet, allow_thinking=True), actor=ACTOR)
    assert off.finish_reason in ("stop", "length") and on.finish_reason in ("stop", "length")
    assert off.thinking == "" or "thinking" in off.unapplied  # off, or it says it wasn't
    assert off.usage.prompt_tokens > 0


async def test_chat_a_stream_gives_pieces_and_ends_well(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    request = replace(
        ask(needed("FOURCE_TEST_MODEL_CHAT"), "Count to five.", 32), allow_thinking=False
    )
    async with database.org_session(first) as session:
        async with gateway.stream(session, request, actor=ACTOR) as stream:
            pieces = [chunk async for chunk in stream]
    assert pieces and not stream.failed
    assert stream.finish_reason in ("stop", "length")


async def test_chat_an_over_long_prompt_is_refused(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    chat = needed("FOURCE_TEST_MODEL_CHAT")
    async with database.org_session(first) as session:
        context = await context_of(gateway, session, chat)
        # More than 8 bytes of text for every token of context: a server that refuses says so,
        # and one that cuts the prompt silently is caught by the floor (design D31).
        text = SENTENCE * (context * 9 // len(SENTENCE) + 1)
        with pytest.raises(ModelContextExceeded):
            await gateway.complete(session, ask(chat, text, 8), actor=ACTOR)


async def test_chat_top_k_is_applied_or_named(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    prompt = "Continue the list: one, two, three,"
    request = ChatRequest(
        model=needed("FOURCE_TEST_MODEL_CHAT"),
        messages=(Message("user", prompt),),
        max_tokens=12,
        temperature=1.5,
        top_k=1,
        allow_thinking=False,
    )
    async with database.org_session(first) as session:
        # The same prompt once first, so the two answers compared find the same cached prefix.
        await gateway.complete(session, request, actor=ACTOR)
        one = await gateway.complete(session, request, actor=ACTOR)
        two = await gateway.complete(session, request, actor=ACTOR)
    assert gateway.kind is not None
    if PROFILES[gateway.kind].top_k is None:
        assert "top_k" in one.unapplied  # never sent to a server not known to apply it
    else:
        assert "top_k" not in one.unapplied
        assert one.text == two.text  # one token to choose from at each step: one answer


async def test_chat_a_text_model_refuses_an_image(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    request = ask(
        needed("FOURCE_TEST_MODEL_CHAT"), "What colour is this?", 8, Image("image/png", png())
    )
    async with database.org_session(first) as session:
        with pytest.raises(ModelUnsupported) as refused:
            await gateway.complete(session, request, actor=ACTOR)
    assert refused.value.reason in ("no_vision", "image_type")


async def test_ollama_keeps_a_model_another_client_loaded(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    chat = needed("FOURCE_TEST_MODEL_CHAT")
    await gateway.models()
    if gateway.kind != "ollama":
        pytest.fail("this check is for Ollama: select it with -k ollama on an Ollama server only")
    root = needed("FOURCE_TEST_MODEL_URL").rstrip("/").removesuffix("/v1")
    body: dict[str, object] = {"model": chat, "prompt": "Hi", "stream": False}
    async with httpx.AsyncClient(base_url=root, timeout=TIMEOUT, trust_env=False) as other:

        async def load_duration() -> int:
            answer = await other.post("/api/generate", json={**body, "options": {"num_predict": 1}})
            answer.raise_for_status()
            found = cast(dict[str, object], answer.json()).get("load_duration")
            return found if isinstance(found, int) else 0

        await load_duration()  # another client loads the model with the server's own settings
        async with database.org_session(first) as session:
            await gateway.complete(session, ask(chat, "Hi", 1), actor=ACTOR)
        after = await load_duration()  # a reload caused by 4CE's call would show here
        (
            await other.post("/api/generate", json={"model": chat, "keep_alive": 0})
        ).raise_for_status()
        forced = await load_duration()  # a load from nothing, for scale
    assert after * 4 < forced


async def test_embed_vectors_are_unit_length_and_an_over_long_text_is_refused(
    orgs: Orgs, gateway: Gateway
) -> None:
    database, first, _ = orgs
    embed = needed("FOURCE_TEST_MODEL_EMBED")
    async with database.org_session(first) as session:
        result = await gateway.embed(
            session, EmbedRequest(model=embed, texts=("a cat", "a dog")), actor=ACTOR
        )
        assert all(math.isclose(math.fsum(x * x for x in v), 1.0) for v in result.vectors)
        if gateway.kind in ("llamacpp", "ollama", "vllm"):  # the servers that refuse one (D36)
            long = EmbedRequest(model=embed, texts=(SENTENCE * 700,))
            with pytest.raises(ModelContextExceeded):
                await gateway.embed(session, long, actor=ACTOR)


async def test_vision_an_image_is_answered(orgs: Orgs, gateway: Gateway) -> None:
    database, first, _ = orgs
    request = ask(
        needed("FOURCE_TEST_MODEL_VISION"),
        "What colour is this square? One word.",
        16,
        Image("image/png", png()),
    )
    async with database.org_session(first) as session:
        result = await gateway.complete(session, request, actor=ACTOR)
    assert result.text.strip() or result.finish_reason == "length"
