"""Ollama's own API (design D30): `/api/chat` and `/api/embed` with `truncate: false`, so an
over-long input is refused before it is processed instead of cut silently, as its
OpenAI-compatible routes do; the settings in `options`, where all of them apply; the model list
from `/api/tags` and the contexts of loaded models from `/api/ps`. A model Ollama would run on
another host is never sent anything."""

import base64
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import cast

from fource.models.errors import ModelFailed
from fource.models.link import Link, classify
from fource.models.profiles import PROFILES, Catalogue, settings, thinking_off
from fource.models.streams import (
    Ending,
    JsonObject,
    Piece,
    Reply,
    count,
    finish_reason,
    lines,
    ndjson_objects,
    parse_object,
    vector,
    whole,
)
from fource.models.types import ChatRequest, ModelInfo, ServerKind

_PROFILE = PROFILES["ollama"]


def _objects(found: JsonObject, key: str) -> list[JsonObject]:
    items = found.get(key)
    if items is None:
        return []
    if not isinstance(items, list):
        raise ModelFailed("unreadable")
    return [cast(JsonObject, item) for item in cast(list[object], items) if isinstance(item, dict)]


def _strings(value: object) -> list[object]:
    return cast(list[object], value) if isinstance(value, list) else []


def remote(row: JsonObject) -> bool:
    """Whether Ollama would send this model's requests to another host: a model pulled from a
    remote one (`remote_host`, `remote_model`), or a cloud name (`:cloud` or a `-cloud` tag),
    which it proxies to its cloud service (design D30)."""
    if row.get("remote_host") or row.get("remote_model"):
        return True
    _, colon, tag = str(row.get("name")).rpartition(":")
    tag = tag.strip().lower()
    return bool(colon) and (tag == "cloud" or ("/" not in tag and tag.endswith("-cloud")))


def chat_body(request: ChatRequest, info: ModelInfo) -> tuple[JsonObject, tuple[str, ...]]:
    """The request as `/api/chat` takes it: every setting in `options`, `num_predict` for the
    answer's length, images as base64, `truncate: false`, and `think: false` to switch thinking
    off. No `shift`, `num_ctx` or `keep_alive`: a value other than the loaded model's would
    reload it (design D30, Q-M3)."""
    options, unapplied = settings(request, _PROFILE)
    switch, stuck = thinking_off(request, info, _PROFILE)
    messages: list[object] = []
    for message in request.messages:
        sent: JsonObject = {"role": message.role, "content": message.text}
        if message.images:
            sent["images"] = [
                base64.b64encode(image.data).decode("ascii") for image in message.images
            ]
        messages.append(sent)
    body: JsonObject = {
        "model": request.model,
        "messages": messages,
        "stream": True,
        "truncate": False,
        "options": {"num_predict": request.max_tokens, **options},
        **switch,
    }
    return body, unapplied + (("thinking",) if stuck else ())


async def read_lines(chunks: AsyncIterator[bytes]) -> AsyncGenerator[Piece | Ending]:
    """The pieces of an `/api/chat` answer, then its Ending. It succeeded only when a line said
    `done: true`; a line with an `error` fails it, as a crashed runner leaves one (design D34)."""
    async for line in ndjson_objects(lines(chunks)):
        if "error" in line:
            raise classify(200, str(line.get("error")), kind="ollama")
        message = line.get("message")
        message = cast(JsonObject, message) if isinstance(message, dict) else {}
        text, thinking = message.get("content"), message.get("thinking")
        text = text if isinstance(text, str) else ""
        thinking = thinking if isinstance(thinking, str) else ""
        if text or thinking:
            yield Piece(text, thinking)
        if line.get("done") is True:
            prompt, answer = line.get("prompt_eval_count"), line.get("eval_count")
            yield Ending(finish_reason(line.get("done_reason")), count(prompt), count(answer))
            return
    raise ModelFailed("ended")


class OllamaNative:
    """The Ollama server behind `link`, over its own API at `link.root`."""

    kind: ServerKind = "ollama"

    def __init__(self, link: Link) -> None:
        self._link = link

    def listed_as(self, model: str) -> str:
        """The id under which Ollama lists `model`: with `:latest` when it names no tag, as
        Ollama serves it (a tag follows the last `:` after the last `/`)."""
        name = model.rsplit("/", 1)[-1]
        return model if ":" in name else f"{model}:latest"

    async def _get(self, path: str, deadline: float) -> JsonObject:
        status, body = await self._link.get(f"{self._link.root}{path}", deadline=deadline)
        if status != 200:
            raise ModelFailed("failed")
        return parse_object(body)

    async def catalogue(self, *, deadline: float) -> Catalogue:
        """The models `/api/tags` lists, with their capabilities, and the context of each loaded
        one from `/api/ps` (its trained length is never what a request gets, design D31). A
        model Ollama would send elsewhere is kept apart, to be refused."""
        rows = _objects(await self._get("/api/tags", deadline), "models")
        loaded = {
            row.get("name"): count(row.get("context_length"))
            for row in _objects(await self._get("/api/ps", deadline), "models")
        }
        models: list[ModelInfo] = []
        away: set[str] = set()
        for row in rows:
            name = row.get("name")
            if not isinstance(name, str):
                continue
            if remote(row):
                away.add(name)
                continue
            caps = _strings(row.get("capabilities"))
            details = row.get("details")
            details = cast(JsonObject, details) if isinstance(details, dict) else {}
            models.append(
                ModelInfo(
                    name,
                    context_tokens=loaded.get(name),
                    embedding_length=count(details.get("embedding_length")),
                    vision="vision" in caps,
                    embedding="embedding" in caps,
                    thinking="thinking" in caps,
                    loaded=name in loaded,
                )
            )
        return Catalogue(tuple(models), frozenset(away))

    @asynccontextmanager
    async def chat(
        self, request: ChatRequest, info: ModelInfo, *, deadline: float
    ) -> AsyncGenerator[Reply]:
        body, unapplied = chat_body(request, info)
        url = f"{self._link.root}/api/chat"
        async with self._link.open(url, body, kind="ollama", deadline=deadline) as chunks:
            events = read_lines(chunks)
            try:
                yield Reply(unapplied, events)
            finally:
                await events.aclose()

    async def embed(
        self, model: str, texts: Sequence[str], *, deadline: float
    ) -> tuple[list[tuple[float, ...]], int | None]:
        """The vectors of `texts` from `/api/embed` with `truncate: false`, which refuses an
        over-long text; its answer has no index, so the vectors are in the texts' order, and
        their count must match."""
        body: JsonObject = {"model": model, "input": list(texts), "truncate": False}
        url = f"{self._link.root}/api/embed"
        async with self._link.open(
            url, body, kind="ollama", deadline=deadline, embed=True
        ) as chunks:
            answer = parse_object(await whole(chunks))
        vectors = answer.get("embeddings")
        if not isinstance(vectors, list) or len(cast(list[object], vectors)) != len(texts):
            raise ModelFailed("unreadable")
        found = [vector(each) for each in cast(list[object], vectors)]
        return found, count(answer.get("prompt_eval_count"))
