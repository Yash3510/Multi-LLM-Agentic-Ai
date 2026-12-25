"""The one connection to the model server (design D20, D21, D22): an HTTP client that reads
nothing from the environment, follows no redirect and asks for answers as sent; the retries
and load waits that are safe before any answer arrived; and what a refusal means, from its
status and the server's text, which is matched and never copied (a server can quote the
request in it). The only module in 4CE that sends a request to a model server."""

import logging
import re

import anyio
import httpx

from fource.models.errors import (
    ModelContextExceeded,
    ModelError,
    ModelFailed,
    ModelUnavailable,
    ModelUnsupported,
)
from fource.models.streams import MAX_ANSWER_BYTES
from fource.models.types import MAX_COUNT, ServerKind

CONNECT_SECONDS = 5.0
# Lists and detection: 2 s to connect and 5 s to read (design D29).
GET_TIMEOUT = httpx.Timeout(5.0, connect=2.0)

# httpx logs every request's URL at INFO, and httpcore the host and port at DEBUG: keep both
# above that, whatever level the root logger is given, so no log line names the model server.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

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


def _loading(status: int, body: bytes) -> bool:
    return status == 503 and b"loading model" in body.lower()


async def _read(response: httpx.Response, cap: int) -> bytes:
    """The body, refused past `cap` bytes."""
    received = bytearray()
    async for chunk in response.aiter_bytes():
        received += chunk
        if len(received) > cap:
            raise ModelFailed("too_large")
    return bytes(received)


class Link:
    """The client for the model server at `base` (FOURCE_MODEL_SERVER_URL, such as
    http://localhost:1234/v1); `root` is the same without a trailing /v1, where Ollama's and LM
    Studio's own routes are. It reads no proxy, certificate or credential setting from the
    environment and follows no redirect, so requests go to this server and nowhere else.
    `pause` scales every wait (tests make them short)."""

    def __init__(
        self,
        base: str,
        *,
        api_key: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        pause: float = 1.0,
    ) -> None:
        self.base = base.rstrip("/")
        self.root = self.base.removesuffix("/v1")
        # Answers come as sent: a small compressed body could inflate far past the caps.
        headers = {"Accept-Encoding": "identity"}
        if api_key is not None:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.AsyncClient(
            headers=headers,
            timeout=httpx.Timeout(None, connect=CONNECT_SECONDS),
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        )
        self._pause = pause

    async def _get_once(self, url: str) -> tuple[int, bytes]:
        try:
            async with self._client.stream("GET", url, timeout=GET_TIMEOUT) as response:
                return response.status_code, await _read(response, MAX_ANSWER_BYTES)
        except (httpx.ConnectError, httpx.TimeoutException):
            raise ModelUnavailable("unreachable") from None
        except httpx.DecodingError:
            raise ModelFailed("unreadable") from None
        except httpx.TransportError:
            raise ModelFailed("broken") from None

    async def _wait(self, deadline: float) -> None:
        if anyio.current_time() + self._pause > deadline:
            raise ModelUnavailable("loading")
        await anyio.sleep(self._pause)

    async def get(self, url: str, *, deadline: float | None = None) -> tuple[int, bytes]:
        """One GET of a list or a probe: its status and body. A refusal of the key (401, 403),
        no server, or a server error raises ModelUnavailable; llama.cpp loading its model is
        waited out until `deadline`, and without one (health) it raises at once."""
        status, body = await self._get_once(url)
        while _loading(status, body) and deadline is not None:
            await self._wait(deadline)
            status, body = await self._get_once(url)
        if _loading(status, body):
            raise ModelUnavailable("loading")
        if status in (401, 403):
            raise ModelUnavailable("auth")
        if status >= 500:
            raise ModelUnavailable("unavailable")
        return status, body

    async def close(self) -> None:
        await self._client.aclose()
