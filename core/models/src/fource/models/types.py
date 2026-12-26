"""What 4CE asks a model and what comes back (ADR-0045): checked when built, and free of any
one server's wire format. Text, thinking, images, stop strings and vectors are left out of every
repr, so a request or a result printed into a log never carries content."""

import math
import re
from dataclasses import dataclass, field
from typing import Literal

Role = Literal["system", "user", "assistant"]
ROLES = frozenset({"system", "user", "assistant"})
MAX_IMAGE_BYTES = 20 * 1024 * 1024
# What each image type starts with; WebP is RIFF, a size, then WEBP (design D35).
_MAGIC = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/gif": (b"GIF87a", b"GIF89a"),
    "image/webp": (b"RIFF",),
}


@dataclass(frozen=True)
class Image:
    media_type: str
    data: bytes = field(repr=False)

    def __post_init__(self) -> None:
        starts = _MAGIC.get(self.media_type)
        if starts is None:
            raise ValueError("an image is image/png, image/jpeg, image/webp or image/gif")
        if not 0 < len(self.data) <= MAX_IMAGE_BYTES:
            raise ValueError("an image is 1 byte to 20 MiB")
        webp = self.media_type != "image/webp" or self.data[8:12] == b"WEBP"
        if not self.data.startswith(starts) or not webp:
            raise ValueError("the image's bytes are not of its type")


@dataclass(frozen=True)
class Message:
    role: Role
    text: str = field(repr=False)
    images: tuple[Image, ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError("a message's role is system, user or assistant")
        if self.images and self.role != "user":
            raise ValueError("only a user message carries images")
        if not self.text and not self.images:
            raise ValueError("a message has text or images")


MAX_EMBED_TEXTS = 2048
MAX_COUNT = 2**31 - 1
_DRIVE = re.compile(r"[A-Za-z]:[/\\]")


def looks_like_a_path(model: str) -> bool:
    """Whether a model id is a file path, as llama.cpp's server lists a model started without
    --alias: it would put the operator's file system into entries and log lines (design D31)."""
    return (
        model.startswith(("/", "\\", "~", "./", "../"))
        or "\\" in model
        or _DRIVE.match(model) is not None
        or model.lower().endswith(".gguf")
    )


def _check_model(model: str) -> None:
    if not 0 < len(model) <= 200 or not model.isprintable() or model != model.strip():
        raise ValueError("a model id is 1 to 200 printable characters")
    if looks_like_a_path(model):
        raise ValueError("a model id is a name, not a file path")


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _within(value: float | None, low: float, high: float, *, above_low: bool = False) -> bool:
    if value is None:
        return True
    if isinstance(value, bool) or not math.isfinite(value):
        return False
    return (low < value if above_low else low <= value) and value <= high


@dataclass(frozen=True)
class ChatRequest:
    """A chat. `max_tokens` is required: without it several servers write to the end of the
    context. A setting left None is not sent, so the server's own default applies."""

    model: str
    messages: tuple[Message, ...]
    max_tokens: int
    temperature: float | None = None
    top_p: float | None = None
    top_k: int | None = None
    min_p: float | None = None
    repetition_penalty: float | None = None
    seed: int | None = None
    stop: tuple[str, ...] = field(default=(), repr=False)
    allow_thinking: bool = True

    def __post_init__(self) -> None:
        _check_model(self.model)
        if not self.messages:
            raise ValueError("a chat needs at least one message")
        if not _whole(self.max_tokens) or not 0 < self.max_tokens <= MAX_COUNT:
            raise ValueError("max_tokens is 1 to 2147483647")
        if not _within(self.temperature, 0.0, 2.0):
            raise ValueError("temperature is 0 to 2")
        if not _within(self.top_p, 0.0, 1.0, above_low=True):
            raise ValueError("top_p is above 0, up to 1")
        if self.top_k is not None and not (_whole(self.top_k) and 0 < self.top_k <= MAX_COUNT):
            raise ValueError("top_k is 1 to 2147483647")
        if not _within(self.min_p, 0.0, 1.0):
            raise ValueError("min_p is 0 to 1")
        if not _within(self.repetition_penalty, 0.0, 2.0, above_low=True):
            raise ValueError("repetition_penalty is above 0, up to 2")
        if self.seed is not None and not (_whole(self.seed) and 0 <= self.seed <= MAX_COUNT):
            raise ValueError("seed is 0 to 2147483647")
        if len(self.stop) > 4 or not all(self.stop):
            raise ValueError("up to 4 stop strings, none empty")


@dataclass(frozen=True)
class EmbedRequest:
    model: str
    texts: tuple[str, ...] = field(repr=False)

    def __post_init__(self) -> None:
        _check_model(self.model)
        if not 0 < len(self.texts) <= MAX_EMBED_TEXTS:
            raise ValueError(f"embed 1 to {MAX_EMBED_TEXTS} texts at a time")
        if not all(text.strip() for text in self.texts):
            raise ValueError("a text to embed is not empty or blank")


FinishReason = Literal["stop", "length", "stopped", "other"]
# The model servers 4CE tells apart (design D29); LM Studio and Bionic serve one API, lmstudio.
ServerKind = Literal["llamacpp", "ollama", "vllm", "lmstudio", "generic"]


@dataclass(frozen=True)
class Usage:
    """Token counts, as the server reported them or as 4CE estimated them (`reported` False)."""

    prompt_tokens: int
    completion_tokens: int
    reported: bool


@dataclass(frozen=True)
class ChatResult:
    model: str
    text: str = field(repr=False)
    thinking: str = field(repr=False)
    finish_reason: FinishReason
    usage: Usage
    unapplied: tuple[str, ...] = ()


@dataclass(frozen=True)
class StreamChunk:
    """One piece of a streamed answer: some answer text, or some of the model's thinking."""

    text: str = field(repr=False)
    thinking: str = field(default="", repr=False)


@dataclass(frozen=True)
class EmbedResult:
    model: str
    vectors: tuple[tuple[float, ...], ...] = field(repr=False)
    usage: Usage


@dataclass(frozen=True)
class ModelInfo:
    """A model the server serves, as the server reports it; None means it doesn't say.
    `context_tokens` is the context a request gets now (not the trained length); `thinking_off`
    says whether the server can switch this model's thinking off."""

    id: str
    context_tokens: int | None = None
    embedding_length: int | None = None
    vision: bool | None = None
    embedding: bool | None = None
    thinking: bool | None = None
    thinking_off: bool | None = None
    loaded: bool | None = None
