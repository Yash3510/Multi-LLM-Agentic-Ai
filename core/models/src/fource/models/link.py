"""What a model server's refusal means (design D21, §6b): its status and text, matched against
what each server is known to send. The text is matched and never copied, since a server can
quote the request in it; only the token counts a context refusal gives are kept."""

import re

from fource.models.errors import (
    ModelContextExceeded,
    ModelError,
    ModelFailed,
    ModelUnavailable,
    ModelUnsupported,
)
from fource.models.types import MAX_COUNT, ServerKind

# Texts that mean the input doesn't fit: llama.cpp's server (context, and an embedding over its
# batch), Ollama (native, with truncate false), vLLM and LM Studio.
_TOO_LONG = (
    "exceed_context_size_error",
    "exceeds the available context size",
    "is too large to process",
    "larger than the max context size",
    "maximum context length",
    "does not fit in context length",
    "input length exceeds the context length",
    "longer than the context length",
)
# llama.cpp's shared context pool ran out under several requests; LM Studio's MLX engine uses
# the same words for an input that doesn't fit.
_POOL = "context size has been exceeded"
# At most 10 digits: int() refuses a longer number with an error of its own.
_PROMPT = (
    re.compile(r'"n_prompt_tokens":\s*([0-9]{1,10})\b'),
    re.compile(r"\(([0-9]{1,10}) tokens\) (?:exceeds|is too large|is larger)"),
    re.compile(r"input has ([0-9]{1,10}) tokens"),
    re.compile(r"prompt contains ([0-9]{1,10}) input tokens"),
)
_CONTEXT = (
    re.compile(r'"n_ctx":\s*([0-9]{1,10})\b'),
    re.compile(r"context size \(([0-9]{1,10}) tokens\)"),
    re.compile(r"maximum context length is ([0-9]{1,10}) tokens"),
    re.compile(r"context length only supports ([0-9]{1,10}) tokens"),
)
_NOT_FOUND = re.compile(r"model '.*' not found|does not exist")


def _count(patterns: tuple[re.Pattern[str], ...], text: str) -> int | None:
    for pattern in patterns:
        found = pattern.search(text)
        if found is not None:
            value = int(found.group(1))
            return value if value <= MAX_COUNT else None
    return None


def _too_long(text: str) -> ModelContextExceeded:
    return ModelContextExceeded(
        prompt_tokens=_count(_PROMPT, text), context_tokens=_count(_CONTEXT, text)
    )


def classify(status: int, text: str, *, kind: ServerKind, embed: bool = False) -> ModelError:
    """The error a refusal means, from its status and the server's text. Status 200 stands for
    an error inside an answer that had begun: an error event, frame or line."""
    said = text.lower()
    if status in (401, 403):  # 403: a loopback-bound Ollama refusing the Host name, or a proxy
        return ModelUnavailable("auth")
    if status == 503 and "loading model" in said:
        return ModelUnavailable("loading")
    if _POOL in said:
        return ModelUnavailable("pool_full") if kind == "llamacpp" else _too_long(said)
    if status == 413 or any(sign in said for sign in _TOO_LONG):
        return _too_long(said)
    if status in (429, 503):
        return ModelUnavailable("busy")
    if "image input is not supported" in said or "multimodal data provided" in said:
        return ModelUnsupported("no_vision")
    if "does not support chat" in said or "does not support logits" in said:
        return ModelUnsupported("no_chat")
    if "does not support embeddings" in said or (status == 501 and embed):
        return ModelUnsupported("no_embeddings")
    if kind != "llamacpp" and status == 404:
        return ModelUnsupported("not_served")
    if status in (400, 404) and _NOT_FOUND.search(said):  # llama.cpp's router: a 400
        return ModelUnsupported("not_served")
    return ModelFailed("error_event" if status == 200 else "failed")


def retry_after(value: str | None) -> float | None:
    """A Retry-After of 0 to 5 seconds in ASCII digits; anything else is not honoured."""
    if value is None or len(value) != 1 or value not in "012345":
        return None
    return float(value)
