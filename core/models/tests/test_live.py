"""The gateway against a real model server, run by hand only (`just test-modelserver`), never in
`just check` or CI. The server and the model ids come from the environment, so no model id is in
a tracked file: FOURCE_TEST_MODEL_URL (with FOURCE_TEST_MODEL_KEY when the server wants a key),
FOURCE_TEST_MODEL_CHAT (a model that reads text only), FOURCE_TEST_MODEL_EMBED and
FOURCE_TEST_MODEL_VISION. Each test is named for the model it needs, so `-k chat`, `-k embed`
and `-k vision` select one server's share; a selected test whose server or model is missing
fails, it never skips."""

import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import replace

import pytest

from fource.db import Database
from fource.models import (
    ChatRequest,
    Gateway,
    Image,
    Message,
)
from fource.models.link import Link

pytestmark = [pytest.mark.anyio, pytest.mark.modelserver]
ACTOR = "user:0190a0b1-0000-7000-8000-00000000000a"
# A small CPU writes a few tokens a second and loads a model in minutes: a wide limit.
TIMEOUT = 900.0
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


def listed(model: str, ids: list[str]) -> bool:
    return model in ids or f"{model}:latest" in ids  # Ollama lists a bare name as :latest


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
