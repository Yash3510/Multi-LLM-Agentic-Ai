"""Reading model answers as they arrive (design D33, D34): server-sent events for the
OpenAI-compatible API, one JSON object per line for Ollama's own API, and the model's thinking
taken out of an answer that carries it inline."""

import json
import math
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass
from typing import cast

from fource.models.errors import ModelFailed
from fource.models.types import MAX_COUNT, FinishReason

MAX_LINE_BYTES = 1024 * 1024
MAX_ANSWER_BYTES = 64 * 1024 * 1024

type JsonObject = dict[str, object]


def _refuse(constant: str) -> object:
    raise ValueError(constant)  # NaN and Infinity are not JSON, and the ledger refuses them


def parse_object(text: str | bytes) -> JsonObject:
    """One JSON object, or ModelFailed: never an internal error for a body a server got wrong."""
    try:
        value: object = json.loads(text, parse_constant=_refuse)
        # A surrogate escaped on its own parses, but no answer, id or hash could hold it.
        json.dumps(value, ensure_ascii=False).encode("utf-8")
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


OPEN, CLOSE = "<think>", "</think>"


class ThinkSplitter:
    """Takes the model's thinking out of answer text that carries it inline: a <think> block at
    the very start (whitespace before it allowed), also when a tag is split across pieces; an
    unclosed block is all thinking; a <think> later in the answer is left alone. With `hold`,
    the answer is kept until `finish`, and one in which </think> comes before any <think> (a
    template that opened the block itself) is thinking up to that tag. Without `hold` such an
    answer is passed on as it comes, and `late_close` tells of it."""

    def __init__(self, *, hold: bool = False) -> None:
        self._hold = hold
        self._state = "start"  # start, inside, after, answer
        self._buffer = ""
        self._tail = ""  # the answer's last characters, where a tag may have begun
        self._held: list[str] = []
        self._opened = False  # the answer began with a block of thinking
        self._decided = False  # a tag in the answer settled whether a late close counts
        self.late_close = False

    def feed(self, content: str) -> tuple[str, str]:
        """The (text, thinking) this piece releases now."""
        self._buffer += content
        if self._state == "start":
            lead = self._buffer.lstrip()
            if lead != OPEN and OPEN.startswith(lead):
                return "", ""  # all whitespace so far, or the opening tag still arriving
            if not lead.startswith(OPEN):
                self._state = "answer"
            else:
                self._state, self._opened, self._buffer = "inside", True, lead[len(OPEN) :]
        if self._state == "inside":
            end = self._buffer.find(CLOSE)
            if end < 0:
                keep = len(CLOSE) - 1  # the closing tag may be split across pieces
                thinking, self._buffer = self._buffer[:-keep], self._buffer[-keep:]
                return "", thinking
            thinking, self._buffer = self._buffer[:end], self._buffer[end + len(CLOSE) :]
            self._state = "after"
            text, more = self.feed("")
            return text, thinking + more
        if self._state == "after":
            self._buffer = self._buffer.lstrip()
            if not self._buffer:
                return "", ""
            self._state = "answer"
        text, self._buffer = self._buffer, ""
        return self._answer(text), ""

    def _answer(self, text: str) -> str:
        window = self._tail + text
        self._tail = window[-(len(CLOSE) - 1) :]
        if not (self._opened or self._decided):
            close, opening = window.find(CLOSE), window.find(OPEN)
            if close >= 0 and (opening < 0 or close < opening):
                self.late_close = self._decided = True
            elif opening >= 0:
                self._decided = True  # a later <think> is left alone
        if self._hold:
            self._held.append(text)
            return ""
        return text

    def finish(self) -> tuple[str, str]:
        """The (text, thinking) left at the end of the answer."""
        rest, self._buffer = self._buffer, ""
        if self._state == "inside":
            return "", rest  # an unclosed block is all thinking
        text = self._answer(rest) if rest.strip() else ""
        if not self._hold:
            return text, ""
        whole = "".join(self._held)
        if self.late_close:
            end = whole.find(CLOSE)
            return whole[end + len(CLOSE) :].lstrip(), whole[:end]
        return whole, ""


async def whole(chunks: AsyncIterable[bytes]) -> bytes:
    """A whole answer, at most 64 MiB."""
    received = bytearray()
    async for chunk in chunks:
        received += chunk
        if len(received) > MAX_ANSWER_BYTES:
            raise ModelFailed("too_large")
    return bytes(received)


def vector(value: object) -> tuple[float, ...]:
    """An embedding as finite floats, or ModelFailed: a server's vector is never trusted."""
    if not isinstance(value, list):
        raise ModelFailed("unreadable")
    numbers: list[float] = []
    for number in cast(list[object], value):
        if not isinstance(number, int | float) or isinstance(number, bool):
            raise ModelFailed("unreadable")
        try:
            numbers.append(float(number))
        except OverflowError:  # an integer too large for a float
            raise ModelFailed("unreadable") from None
    if not all(math.isfinite(number) for number in numbers):  # 1e999 reads as infinity
        raise ModelFailed("unreadable")
    return tuple(numbers)


def count(value: object) -> int | None:
    """A token count a server reported: an integer from 0 to 2³¹−1, else none (design D34)."""
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_COUNT:
        return value
    return None


def finish_reason(value: object) -> FinishReason:
    """4CE's word for how an answer ended; a server's own string never goes further, so an odd
    one can't reach the ledger (design D19)."""
    if value == "stop":
        return "stop"
    if value == "length":
        return "length"
    return "other"


@dataclass(frozen=True)
class Piece:
    """Some of an answer as the server sent it: content, and thinking from its own field."""

    text: str
    thinking: str = ""


@dataclass(frozen=True)
class Ending:
    """How an answer that ended well ended: 4CE's finish reason and the counts the server gave."""

    finish_reason: FinishReason
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass(frozen=True)
class Reply:
    """An answer being read: its pieces, then one Ending; `unapplied` names the settings the
    server could not be sent. Reading raises a ModelError when the answer fails."""

    unapplied: tuple[str, ...]
    events: AsyncIterator[Piece | Ending]
