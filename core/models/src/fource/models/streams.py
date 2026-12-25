"""Reading model answers as they arrive (design D33, D34): server-sent events for the
OpenAI-compatible API, and one JSON object per line for Ollama's own API."""

import json
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass
from typing import cast

from fource.models.errors import ModelFailed

MAX_LINE_BYTES = 1024 * 1024
MAX_ANSWER_BYTES = 64 * 1024 * 1024

type JsonObject = dict[str, object]


def _refuse(constant: str) -> object:
    raise ValueError(constant)  # NaN and Infinity are not JSON, and the ledger refuses them


def parse_object(text: str | bytes) -> JsonObject:
    """One JSON object, or ModelFailed: never an internal error for a body a server got wrong."""
    try:
        value: object = json.loads(text, parse_constant=_refuse)
    except (ValueError, RecursionError):  # RecursionError: nested too deep to read
        raise ModelFailed("unreadable") from None
    if not isinstance(value, dict):
        raise ModelFailed("unreadable")
    return cast(JsonObject, value)


async def lines(chunks: AsyncIterable[bytes]) -> AsyncIterator[str]:
    """The lines of a body, ended by LF, CRLF or CR; each at most 1 MiB, all at most 64 MiB."""
    pending, total, after_cr = bytearray(), 0, False
    async for chunk in chunks:
        if not chunk:
            continue
        total += len(chunk)
        if total > MAX_ANSWER_BYTES:
            raise ModelFailed("too_large")
        if after_cr and chunk.startswith(b"\n"):
            chunk = chunk[1:]  # the LF of a CRLF split between two reads
        after_cr = chunk.endswith(b"\r")
        pending += chunk
        while True:
            ends = [at for at in (pending.find(b"\n"), pending.find(b"\r")) if at >= 0]
            if not ends:
                break
            end = min(ends)
            if end > MAX_LINE_BYTES:
                raise ModelFailed("too_large")
            line = bytes(pending[:end])
            crlf = pending.startswith(b"\r\n", end)
            del pending[: end + (2 if crlf else 1)]
            yield line.decode("utf-8", errors="replace")
        if len(pending) > MAX_LINE_BYTES:
            raise ModelFailed("too_large")
    if pending:
        yield bytes(pending).decode("utf-8", errors="replace")


@dataclass(frozen=True)
class Event:
    """One server-sent event: its data lines joined, and whether it was an `event: error`."""

    data: str
    error: bool = False


async def sse_events(source: AsyncIterable[str]) -> AsyncIterator[Event | None]:
    """The events of a server-sent event stream; None for a comment line (a keep-alive, which
    is no progress). An event ends at a blank line, or at the end of the stream."""
    data: list[str] = []
    error = False
    async for line in source:
        if not line:
            if data:
                yield Event("\n".join(data), error)
            data, error = [], False
            continue
        if line.startswith(":"):
            yield None
            continue
        name, _, value = line.partition(":")
        value = value.removeprefix(" ")
        if name == "data":
            data.append(value)
        elif name == "event":
            error = value == "error"
    if data:
        yield Event("\n".join(data), error)


async def ndjson_objects(source: AsyncIterable[str]) -> AsyncIterator[JsonObject]:
    """One JSON object per line, as Ollama's own API streams; blank lines are skipped."""
    async for line in source:
        if line.strip():
            yield parse_object(line)
