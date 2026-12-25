"""The OpenAI-compatible API (design D18, D32-D35): llama.cpp's server, vLLM, LM Studio, Bionic
and any other server that speaks it. Each request is built from its kind's profile; every answer
is read as a stream of server-sent events, whose end decides whether it succeeded."""

import base64
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

from fource.models.errors import ModelFailed
from fource.models.link import Link, classify
from fource.models.profiles import Profile, settings, thinking_off
from fource.models.streams import (
    Ending,
    JsonObject,
    Piece,
    Reply,
    count,
    finish_reason,
    lines,
    parse_object,
    sse_events,
)
from fource.models.types import ChatRequest, FinishReason, Message, ModelInfo, ServerKind


def _content(message: Message) -> object:
    """Text, or content parts with each image as a data URL: never a URL a server would fetch."""
    if not message.images:
        return message.text
    parts: list[object] = [{"type": "text", "text": message.text}] if message.text else []
    for image in message.images:
        data = base64.b64encode(image.data).decode("ascii")
        url = f"data:{image.media_type};base64,{data}"
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts


def chat_body(
    request: ChatRequest, info: ModelInfo, profile: Profile
) -> tuple[JsonObject, tuple[str, ...]]:
    """The request as `profile`'s server takes it, and the settings it can't apply. Always a
    stream that ends with the usage, so `complete` and `stream` read alike (design D18, D34);
    always `max_tokens`, never `max_completion_tokens`, which some servers ignore (D32)."""
    sampling, unapplied = settings(request, profile)
    switch, stuck = thinking_off(request, info, profile)
    body: JsonObject = {
        "model": request.model,
        "messages": [{"role": m.role, "content": _content(m)} for m in request.messages],
        "max_tokens": request.max_tokens,
        **sampling,
        **switch,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    return body, unapplied + (("thinking",) if stuck else ())


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


async def read_events(
    chunks: AsyncIterator[bytes], kind: ServerKind
) -> AsyncGenerator[Piece | Ending]:
    """The pieces of a streamed answer, then its Ending. It succeeded only when a choice gave a
    finish reason and `[DONE]` arrived; an error event or an event with a top-level `error`
    fails it even when `[DONE]` follows, and so does an end without both (design D34)."""
    finish: FinishReason | None = None
    usage: JsonObject = {}
    done = False
    async for event in sse_events(lines(chunks)):
        if event is None or done:  # a comment line, or anything after [DONE]
            continue
        if event.data == "[DONE]":
            done = True
            continue
        data = parse_object(event.data)
        if event.error or "error" in data:
            raise classify(200, event.data, kind=kind)
        choices = data.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            choice = cast(JsonObject, choices[0])
            delta = choice.get("delta")
            delta = cast(JsonObject, delta) if isinstance(delta, dict) else {}
            # The thinking's field is reasoning_content or reasoning, by server (design D33).
            thinking = _text(delta.get("reasoning_content")) or _text(delta.get("reasoning"))
            text = _text(delta.get("content"))
            if text or thinking:
                yield Piece(text, thinking)
            if choice.get("finish_reason") is not None:
                finish = finish_reason(choice.get("finish_reason"))
        if isinstance(data.get("usage"), dict):  # the last event; its `choices` is empty
            usage = cast(JsonObject, data["usage"])
    if finish is None or not done:
        raise ModelFailed("ended")
    yield Ending(finish, count(usage.get("prompt_tokens")), count(usage.get("completion_tokens")))


class OpenAICompatible:
    """One server of `profile`'s kind behind `link`, over its OpenAI-compatible routes."""

    def __init__(self, link: Link, profile: Profile) -> None:
        self._link = link
        self._profile = profile
        self.kind: ServerKind = profile.kind

    def listed_as(self, model: str) -> str:
        """The id under which the server lists `model`: the same id on this API."""
        return model

    @asynccontextmanager
    async def chat(
        self, request: ChatRequest, info: ModelInfo, *, deadline: float
    ) -> AsyncGenerator[Reply]:
        body, unapplied = chat_body(request, info, self._profile)
        url = f"{self._link.base}/chat/completions"
        async with self._link.open(url, body, kind=self.kind, deadline=deadline) as chunks:
            events = read_events(chunks, self.kind)
            try:
                yield Reply(unapplied, events)
            finally:
                await events.aclose()
