"""The model gateway (master plan §7.6, ADR-0045): the one way to the configured model server.
It finds the server's kind (design D29), once, reads its model list as the server reports it
(D31) and answers whether the server is up (D23)."""

from collections.abc import Generator, Sequence
from contextlib import AbstractAsyncContextManager, contextmanager
from typing import Literal, Protocol

import anyio
import httpx

from fource.common import Settings
from fource.ledger import canonical, sha256_hex
from fource.models.errors import ModelError, ModelTimeout, ModelUnavailable
from fource.models.link import Link
from fource.models.ollama_api import OllamaNative
from fource.models.openai_api import OpenAICompatible
from fource.models.profiles import PROFILES, Catalogue, detect
from fource.models.streams import Reply, parse_object
from fource.models.types import ChatRequest, ModelInfo, ServerKind

PING_SECONDS = 3.0
LIST_SECONDS = 60.0


class ModelServer(Protocol):
    """One model server, whatever API it speaks: OpenAICompatible or OllamaNative."""

    kind: ServerKind

    def listed_as(self, model: str) -> str: ...

    async def catalogue(self, *, deadline: float) -> Catalogue: ...

    def chat(
        self, request: ChatRequest, info: ModelInfo, *, deadline: float
    ) -> AbstractAsyncContextManager[Reply]: ...

    async def embed(
        self, model: str, texts: Sequence[str], *, deadline: float
    ) -> tuple[list[tuple[float, ...]], int | None]: ...


def _adapter(link: Link, kind: ServerKind) -> ModelServer:
    return OllamaNative(link) if kind == "ollama" else OpenAICompatible(link, PROFILES[kind])


@contextmanager
def _within(seconds: float) -> Generator[None]:
    try:
        with anyio.fail_after(seconds):
            yield
    except TimeoutError:
        raise ModelTimeout() from None


def chat_inputs(request: ChatRequest) -> str:
    """The SHA-256 of a chat request as the caller built it (design D19): the model id, the
    messages with each image as its own SHA-256, the settings that were set and whether thinking
    was allowed. Never the wire body, so one request hashes alike on every server."""
    messages: list[object] = [
        {
            "role": message.role,
            "text": message.text,
            "images": [
                {"media_type": image.media_type, "sha256": sha256_hex(image.data)}
                for image in message.images
            ],
        }
        for message in request.messages
    ]
    named: dict[str, object] = {
        "max_tokens": request.max_tokens,
        "temperature": request.temperature,
        "top_p": request.top_p,
        "top_k": request.top_k,
        "min_p": request.min_p,
        "repetition_penalty": request.repetition_penalty,
        "seed": request.seed,
        "stop": list(request.stop) or None,
    }
    settings = {name: value for name, value in named.items() if value is not None}
    form = {"model": request.model, "messages": messages, **settings}
    return sha256_hex(canonical({**form, "allow_thinking": request.allow_thinking}))


class Gateway:
    """The one way to a model server. Without a link (no FOURCE_MODEL_SERVER_URL) it is off:
    models() raises model_unavailable (`off`) and ping() says no. `kind` is the server's kind,
    or auto to find it on first need; `timeout` is design D20's limit; `concurrency` is to cap
    this process's chat and embedding requests in flight."""

    def __init__(
        self,
        link: Link | None,
        *,
        kind: ServerKind | Literal["auto"] = "auto",
        timeout: float = 300.0,
        concurrency: int = 4,
    ) -> None:
        self._link = link
        self._server = None if link is None or kind == "auto" else _adapter(link, kind)
        self._timeout = timeout
        # A semaphore, not a CapacityLimiter: one task may hold a stream and make another call.
        self._limit = anyio.Semaphore(concurrency)
        self._finding = anyio.Lock()
        self._listed: tuple[ModelServer, float, Catalogue] | None = None

    @property
    def configured(self) -> bool:
        return self._link is not None

    @property
    def kind(self) -> ServerKind | None:
        """The server's kind, once set or found."""
        return None if self._server is None else self._server.kind

    async def _ready(self, deadline: float) -> ModelServer:
        if self._link is None:
            raise ModelUnavailable("off")
        if self._server is not None:
            return self._server
        async with self._finding:  # one search at a time: the others use what it found
            if self._server is not None:
                return self._server
            kind, keep = await detect(self._link, deadline=deadline)
            server = _adapter(self._link, kind)
            if keep:
                self._server = server
            return server

    async def _catalogue(self, server: ModelServer, deadline: float, *, again: bool) -> Catalogue:
        """The server's list, fetched at most once a minute unless asked `again`."""
        listed, now = self._listed, anyio.current_time()
        if again or listed is None or listed[0] is not server or now - listed[1] > LIST_SECONDS:
            listed = self._listed = (server, now, await server.catalogue(deadline=deadline))
        return listed[2]

    async def models(self) -> tuple[ModelInfo, ...]:
        """What the server serves now, as it reports it. Finds the kind first if needed. Not a
        call to a model, so it records nothing."""
        deadline = anyio.current_time() + self._timeout
        with _within(self._timeout):
            server = await self._ready(deadline)
            return (await self._catalogue(server, deadline, again=True)).models

    async def ping(self) -> bool:
        """Health's question (design D23): one GET of one model list with the key, within
        PING_SECONDS, never retried, never waiting for a load and never finding the kind."""
        if self._link is None:
            return False
        if self.kind == "ollama":
            url = f"{self._link.root}/api/tags"
        else:
            url = f"{self._link.base}/models"
        with anyio.move_on_after(PING_SECONDS):
            try:
                status, body = await self._link.get(url)
                if status == 200:
                    parse_object(body)  # a list is a JSON object
                    return True
            except ModelError:
                pass
        return False

    async def close(self) -> None:
        if self._link is not None:
            await self._link.close()


def open_gateway(
    settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
) -> Gateway:
    """The gateway to the server FOURCE_MODEL_SERVER_URL names, of the kind
    FOURCE_MODEL_SERVER_KIND says (auto: found on first use), with its time limit and its cap on
    requests in flight; off when no URL is set. Nothing is sent until it is asked something.
    Tests pass a `transport` that plays the server."""
    if settings.model_server_url is None:
        return Gateway(None)
    key = settings.model_server_api_key
    link = Link(
        settings.model_server_url,
        api_key=None if key is None else key.get_secret_value(),
        transport=transport,
    )
    return Gateway(
        link,
        kind=settings.model_server_kind,
        timeout=settings.model_timeout_seconds,
        concurrency=settings.model_concurrency,
    )
