"""The OpenAI-compatible API (design D18, D32-D35): llama.cpp's server, vLLM, LM Studio, Bionic
and any other server that speaks it. Each request is built from its kind's profile; every answer
is read as a stream of server-sent events, whose end decides whether it succeeded."""

import base64
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import cast

from fource.models.errors import ModelFailed, ModelUnsupported
from fource.models.link import Link, classify
from fource.models.profiles import Catalogue, Profile, settings, thinking_off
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
    vector,
    whole,
)
from fource.models.types import (
    ChatRequest,
    FinishReason,
    Message,
    ModelInfo,
    ServerKind,
    looks_like_a_path,
)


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


def _objects(found: JsonObject, key: str) -> list[JsonObject]:
    """The objects listed under `key`: none for `null`, and unreadable for anything else."""
    items = found.get(key)
    if items is None:
        return []
    if not isinstance(items, list):
        raise ModelFailed("unreadable")
    return [cast(JsonObject, item) for item in cast(list[object], items) if isinstance(item, dict)]


def _field(value: object, *path: str) -> object:
    """The value at `path` in nested objects, or None where one is missing."""
    for key in path:
        if not isinstance(value, dict):
            return None
        value = cast(JsonObject, value).get(key)
    return value


def _lmstudio(model_id: str, models: list[JsonObject]) -> ModelInfo:
    """A model from LM Studio's own list: matched on a loaded instance's id first, then on the
    model's key; the context is the loaded instance's, never the trained length (design D31)."""
    for model in models:
        for instance in _objects(model, "loaded_instances"):
            if instance.get("id") == model_id:
                return _lmstudio_info(model_id, model, instance)
    for model in models:
        if model.get("key") == model_id:
            return _lmstudio_info(model_id, model, None)
    return ModelInfo(model_id)


def _lmstudio_info(model_id: str, model: JsonObject, instance: JsonObject | None) -> ModelInfo:
    capabilities = model.get("capabilities")
    reasoning = _field(model, "capabilities", "reasoning")
    allowed = _field(model, "capabilities", "reasoning", "allowed_options")
    vision = _field(model, "capabilities", "vision")
    return ModelInfo(
        model_id,
        context_tokens=None
        if instance is None
        else count(_field(instance, "config", "context_length")),
        vision=vision if isinstance(vision, bool) else None,
        embedding=model.get("type") == "embedding",
        thinking=None if not isinstance(capabilities, dict) else isinstance(reasoning, dict),
        thinking_off=None
        if not isinstance(allowed, list)
        else "off" in cast(list[object], allowed),
        loaded=instance is not None,
    )


class OpenAICompatible:
    """One server of `profile`'s kind behind `link`, over its OpenAI-compatible routes."""

    def __init__(self, link: Link, profile: Profile) -> None:
        self._link = link
        self._profile = profile
        self.kind: ServerKind = profile.kind

    def listed_as(self, model: str) -> str:
        """The id under which the server lists `model`: the same id on this API."""
        return model

    async def _get(self, url: str, deadline: float) -> JsonObject | None:
        """A list the server has, or None when it answers that it hasn't."""
        status, body = await self._link.get(url, deadline=deadline)
        return parse_object(body) if status == 200 else None

    async def catalogue(self, *, deadline: float) -> Catalogue:
        """The served models with what the server says of each (design D31, §6b): llama.cpp's
        context per request and a single instance's vision, vLLM's context, LM Studio's
        contexts and capabilities from its own list, a generic server's context if it lists
        one. A model named by a file path refuses the whole list: the path would otherwise
        reach every entry and log line."""
        listed = await self._get(f"{self._link.base}/models", deadline)
        if listed is None:
            raise ModelFailed("failed")
        items = [item for item in _objects(listed, "data") if isinstance(item.get("id"), str)]
        if any(looks_like_a_path(cast(str, item["id"])) for item in items):
            raise ModelUnsupported("unnamed")
        if self.kind == "lmstudio":
            own = await self._get(f"{self._link.root}/api/v1/models", deadline)
            models = [] if own is None else _objects(own, "models")
            return Catalogue(tuple(_lmstudio(cast(str, item["id"]), models) for item in items))
        llamacpp = self.kind == "llamacpp"
        router = llamacpp and any("status" in item for item in items)
        vision = await self._vision(deadline) if llamacpp and not router else None
        return Catalogue(
            tuple(
                ModelInfo(
                    cast(str, item["id"]),
                    context_tokens=count(
                        _field(item, "meta", "n_ctx") if llamacpp else item.get("max_model_len")
                    ),
                    embedding_length=count(_field(item, "meta", "n_embd")) if llamacpp else None,
                    vision=vision,
                    loaded=(
                        _field(item, "status", "value") == "loaded"
                        if router
                        else (True if self.kind in ("llamacpp", "vllm") else None)
                    ),
                )
                for item in items
            )
        )

    async def _vision(self, deadline: float) -> bool | None:
        """Whether a single llama.cpp instance reads images; the router's `/props` speaks for no
        one model, so there it stays unknown and a refusal tells."""
        props = await self._get(f"{self._link.root}/props", deadline)
        vision = None if props is None else _field(props, "modalities", "vision")
        return vision if isinstance(vision, bool) else None

    async def embed(
        self, model: str, texts: Sequence[str], *, deadline: float
    ) -> tuple[list[tuple[float, ...]], int | None]:
        """The vectors of `texts`, in their order, and the prompt tokens the server reported.
        Only the model and the texts are sent: no `dimensions`, which servers treat differently,
        and no `encoding_format` (design D36). Vectors are matched by their `index`."""
        body: JsonObject = {"model": model, "input": list(texts)}
        url = f"{self._link.base}/embeddings"
        async with self._link.open(
            url, body, kind=self.kind, deadline=deadline, embed=True
        ) as chunks:
            answer = parse_object(await whole(chunks))
        found: dict[int, tuple[float, ...]] = {}
        for row in _objects(answer, "data"):
            index = count(row.get("index"))
            if index is None or index in found or index >= len(texts):
                raise ModelFailed("unreadable")
            found[index] = vector(row.get("embedding"))
        if len(found) != len(texts):
            raise ModelFailed("unreadable")
        return [found[index] for index in range(len(texts))], count(
            _field(answer, "usage", "prompt_tokens")
        )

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
