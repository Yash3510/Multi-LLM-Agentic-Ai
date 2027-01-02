"""The model gateway (master plan §7.6, ADR-0045): the one way to the configured model server.
It finds the server's kind (design D29), once, reads its model list as the server reports it
(D31), answers whether the server is up (D23), sends a chat for its whole answer or as it is
written and sends texts to be embedded, within time limits and a cap on requests in flight
(D20). It keeps a model's thinking apart from its answer (D33), fails an answer the counts show
was cut or shifted (D31), checks vectors and scales them to unit length (D36) and records each
call that ends well as a hash-only `model.call` entry in the caller's session (D19), naming the
run it was made for when the caller gives one (ADR-0051)."""

import logging
import math
import sys
import time
import uuid
from collections.abc import AsyncGenerator, AsyncIterator, Generator, Sequence
from contextlib import (
    AbstractAsyncContextManager,
    AsyncExitStack,
    asynccontextmanager,
    contextmanager,
)
from typing import Literal, Protocol

import anyio
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import Settings
from fource.ledger import EntryType, append, canonical, sha256_hex
from fource.models.errors import (
    ModelContextExceeded,
    ModelError,
    ModelFailed,
    ModelTimeout,
    ModelUnavailable,
    ModelUnsupported,
)
from fource.models.link import Link
from fource.models.ollama_api import OllamaNative
from fource.models.openai_api import OpenAICompatible
from fource.models.profiles import PROFILES, Catalogue, Profile, detect
from fource.models.streams import Ending, Piece, Reply, ThinkSplitter, parse_object
from fource.models.types import (
    ChatRequest,
    ChatResult,
    EmbedRequest,
    EmbedResult,
    FinishReason,
    ModelInfo,
    ServerKind,
    StreamChunk,
    Usage,
)

PING_SECONDS = 3.0
LIST_SECONDS = 60.0
EMBED_BATCH = 32
_log = logging.getLogger("fource.models")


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


def _logged(operation: str, model: str, kind: str | None, outcome: str, started: float) -> None:
    """One line per call: never the prompt, the answer, the URL, the key or the server's text."""
    milliseconds = round((time.monotonic() - started) * 1000)
    server = kind or "unknown"  # a call can fail before the kind is found
    _log.info(
        "model call %s %s on %s: %s in %d ms", operation, model, server, outcome, milliseconds
    )


def _outcome(error: ModelError) -> str:
    return f"{error.code} ({error.reason})"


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


def embed_inputs(request: EmbedRequest) -> str:
    return sha256_hex(canonical({"model": request.model, "texts": list(request.texts)}))


def vectors_sha256(vectors: Sequence[Sequence[float]]) -> str:
    return sha256_hex(canonical({"vectors": [list(vector) for vector in vectors]}))


def _text_bytes(request: ChatRequest) -> int:
    return sum(len(message.text.encode("utf-8")) for message in request.messages)


def _estimate(size: int) -> int:
    """Tokens for `size` bytes of text when the server reported none: one per 4 bytes."""
    return math.ceil(size / 4)


def _check_chat(request: ChatRequest, info: ModelInfo, profile: Profile) -> None:
    """What the server's list says the model can't do is refused before anything is sent."""
    if info.embedding is True:
        raise ModelUnsupported("no_chat")
    images = [image for message in request.messages for image in message.images]
    if images and info.vision is False:
        raise ModelUnsupported("no_vision")
    if any(image.media_type not in profile.image_types for image in images):
        raise ModelUnsupported("image_type")


async def _record(
    session: AsyncSession,
    *,
    actor: str,
    inputs: str,
    outputs: str,
    started: float,
    refs: dict[str, str],
    run: uuid.UUID | None = None,
) -> None:
    """The `model.call` entry: hashes and refs only, in the caller's session (design D19)."""
    duration = str(round((time.monotonic() - started) * 1000))
    await append(
        session,
        EntryType.MODEL_CALL,
        actor=actor,
        inputs_sha256=inputs,
        outputs_sha256=outputs,
        refs={**refs, "duration_ms": duration},
        run_id=run,
    )


class _Chat:
    """A chat answer being read: the gap limit (design D20), the thinking taken out (D33), the
    checks on its last event (D31) and what is recorded (D19)."""

    def __init__(
        self,
        request: ChatRequest,
        info: ModelInfo,
        profile: Profile,
        reply: Reply,
        *,
        timeout: float,
        left: float,
        hold: bool,
    ) -> None:
        self._request, self._info, self._profile = request, info, profile
        self.kind = profile.kind
        self._events = reply.events
        self._unapplied = reply.unapplied
        self._timeout = timeout
        self._left = left  # until the next progress; at first, what the set-up left of it
        self._hold = hold
        self._splitter = ThinkSplitter(hold=hold)
        self._received = 0
        self._thought = False
        self.answer: list[str] = []
        self.ending: Ending | None = None

    async def _pull(self) -> Piece | Ending:
        """The next event. Only the time spent waiting for it counts, and only an event with
        text or thinking is progress: a keep-alive never extends the limit."""
        started = anyio.current_time()
        event: Piece | Ending | None = None
        with anyio.move_on_after(self._left):
            event = await anext(self._events)
        if event is None:
            raise ModelTimeout()
        self._left -= anyio.current_time() - started
        if isinstance(event, Piece) and (event.text or event.thinking):
            self._left = self._timeout
            self._received += len((event.text + event.thinking).encode("utf-8"))
        return event

    def _chunk(self, text: str, thinking: str) -> StreamChunk | None:
        self._thought = self._thought or bool(thinking)
        self.answer.append(text)
        return StreamChunk(text, thinking) if text or thinking else None

    async def next(self) -> StreamChunk | None:
        """The next piece of the answer, or None once it ended well."""
        while self.ending is None:
            event = await self._pull()
            if isinstance(event, Ending):
                self._check(event)
                self.ending = event
                return self._chunk(*self._splitter.finish())
            text, thinking = self._splitter.feed(event.text)
            chunk = self._chunk(text, event.thinking + thinking)
            if chunk is not None:
                return chunk
        return None

    def _check(self, ending: Ending) -> None:
        """Where the kind's server can cut a prompt or shift its context without refusing,
        the reported counts show it (design D31): fewer prompt tokens than one per 8 bytes of
        the request's text, or more tokens in all than the model's context."""
        prompt, written = ending.prompt_tokens, ending.completion_tokens
        if not prompt or written is None:  # zero or missing counts are no report (D34)
            return
        context = self._info.context_tokens
        if self._profile.floor and prompt * 8 < _text_bytes(self._request):
            raise ModelContextExceeded("cut", prompt_tokens=prompt, context_tokens=context)
        if self._profile.shift and context is not None and prompt + written > context:
            raise ModelContextExceeded("shifted", prompt_tokens=prompt, context_tokens=context)

    @property
    def finish_reason(self) -> FinishReason:
        return "stopped" if self.ending is None else self.ending.finish_reason

    def usage(self) -> Usage:
        ending = self.ending
        if ending is not None and ending.prompt_tokens and ending.completion_tokens is not None:
            return Usage(ending.prompt_tokens, ending.completion_tokens, True)
        return Usage(_estimate(_text_bytes(self._request)), _estimate(self._received), False)

    def unapplied(self) -> tuple[str, ...]:
        """The settings the server could not apply, and thinking when it arrived although
        switched off, or stayed in a streamed answer whose template opened the block."""
        late = not self._hold and self._splitter.late_close
        if "thinking" in self._unapplied:
            return self._unapplied
        if late or (self._thought and not self._request.allow_thinking):
            return (*self._unapplied, "thinking")
        return self._unapplied

    def refs(self) -> dict[str, str]:
        usage = self.usage()
        refs = {
            "server_kind": self.kind,
            "finish_reason": self.finish_reason,
            "prompt_tokens": str(usage.prompt_tokens),
            "completion_tokens": str(usage.completion_tokens),
            "usage": "reported" if usage.reported else "estimated",
        }
        if self.unapplied():
            refs["unapplied"] = ",".join(self.unapplied())
        return refs


class ChatStream:
    """A streamed answer: iterate it for StreamChunks, whose text is provisional until the
    block ends without an error. After the block: `finish_reason` (`stopped` when the block was
    left early), `usage` and `unapplied`; `failed` is true once reading it raised, even if the
    caller caught the error, and then nothing is recorded."""

    def __init__(self, chat: _Chat) -> None:
        self._chat = chat
        self.failed = False
        self.error: ModelError | None = None
        self.finish_reason: FinishReason = "stopped"
        self.usage: Usage | None = None
        self.unapplied: tuple[str, ...] = ()

    def __aiter__(self) -> AsyncIterator[StreamChunk]:
        return self

    async def __anext__(self) -> StreamChunk:
        try:
            chunk = await self._chat.next()
        except ModelError as error:
            self.failed, self.error = True, error
            raise
        if chunk is None:
            raise StopAsyncIteration
        return chunk


def _checked(vectors: list[tuple[float, ...]], info: ModelInfo) -> tuple[tuple[float, ...], ...]:
    """The vectors of one call, all of one length (the list's, when it gives one), none all
    zero, each scaled to unit length (design D36). Nothing is kept across calls."""
    lengths = {len(vector) for vector in vectors}
    expected = {info.embedding_length} if info.embedding_length is not None else lengths
    if len(lengths) != 1 or lengths != expected or 0 in lengths:
        raise ModelFailed("unreadable")
    unit: list[tuple[float, ...]] = []
    for vector in vectors:
        norm = math.hypot(*vector)  # squaring the values could overflow or vanish
        if norm < sys.float_info.min or not math.isfinite(norm):  # zero and subnormals too
            raise ModelFailed("unreadable")
        unit.append(tuple(value / norm for value in vector))
    return tuple(unit)


class Gateway:
    """The one way to a model server. Without a link (no FOURCE_MODEL_SERVER_URL) it is off:
    models(), complete(), stream() and embed() raise model_unavailable (`off`) and ping() says
    no. `kind` is the server's kind, or auto to find it on first need; `timeout` is design D20's
    limit; `concurrency` caps this process's chats and embedding batches in flight."""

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

    async def _info(self, server: ModelServer, model: str, deadline: float) -> ModelInfo:
        """The served model `model` names. Refused before anything is sent: an id the list
        doesn't hold, even fetched again (`not_served`), or one the server would send to
        another host (`remote`)."""
        listed = server.listed_as(model)
        for again in (False, True):
            catalogue = await self._catalogue(server, deadline, again=again)
            if listed in catalogue.remote:
                raise ModelUnsupported("remote")
            for info in catalogue.models:
                if info.id == listed:
                    return info
        raise ModelUnsupported("not_served")

    async def _not_found(
        self, server: ModelServer, model: str, error: ModelUnsupported, deadline: float
    ) -> ModelError:
        """A 404 from LM Studio or a generic server means not served only when the list no
        longer holds the id: some servers answer every internal error with 404 (design D21)."""
        if error.reason != "not_served" or server.kind not in ("lmstudio", "generic"):
            return error
        catalogue = await self._catalogue(server, deadline, again=True)
        listed = server.listed_as(model)
        if any(info.id == listed for info in catalogue.models):
            return ModelFailed("failed")
        return error

    async def models(self, *, cached: bool = False) -> tuple[ModelInfo, ...]:
        """What the server serves, as it reports it: read now or, with `cached`, the list
        already held if it is under a minute old, for a caller that asks often. Finds the kind
        first if needed. Not a call to a model, so it records nothing."""
        deadline = anyio.current_time() + self._timeout
        with _within(self._timeout):
            server = await self._ready(deadline)
            return (await self._catalogue(server, deadline, again=not cached)).models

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

    async def _send(
        self, stack: AsyncExitStack, request: ChatRequest, deadline: float
    ) -> tuple[ModelInfo, Profile, Reply]:
        server = await self._ready(deadline)
        info = await self._info(server, request.model, deadline)
        profile = PROFILES[server.kind]
        _check_chat(request, info, profile)
        await self._limit.acquire()
        stack.callback(self._limit.release)
        try:
            reply = await stack.enter_async_context(server.chat(request, info, deadline=deadline))
        except ModelUnsupported as error:
            raise await self._not_found(server, request.model, error, deadline) from None
        return info, profile, reply

    @asynccontextmanager
    async def _chat(self, request: ChatRequest, *, hold: bool) -> AsyncGenerator[_Chat]:
        """A chat sent and ready to read. Finding the kind, the list, waiting for a free
        request and for the server to accept all come within the time limit."""
        deadline = anyio.current_time() + self._timeout
        async with AsyncExitStack() as stack:
            sent = None
            with anyio.move_on_after(self._timeout):
                sent = await self._send(stack, request, deadline)
            if sent is None:
                raise ModelTimeout()
            info, profile, reply = sent
            left = deadline - anyio.current_time()
            yield _Chat(request, info, profile, reply, timeout=self._timeout, left=left, hold=hold)

    async def complete(
        self,
        session: AsyncSession,
        request: ChatRequest,
        *,
        actor: str,
        run: uuid.UUID | None = None,
    ) -> ChatResult:
        """A chat's whole answer. Recorded in `session`, which the caller commits."""
        started = time.monotonic()
        try:
            async with self._chat(request, hold=True) as chat:
                pieces: list[StreamChunk] = []
                while (chunk := await chat.next()) is not None:
                    pieces.append(chunk)
        except ModelError as error:
            _logged("chat", request.model, self.kind, _outcome(error), started)
            raise
        text = "".join(chunk.text for chunk in pieces)
        result = ChatResult(
            model=request.model,
            text=text,
            thinking="".join(chunk.thinking for chunk in pieces),
            finish_reason=chat.finish_reason,
            usage=chat.usage(),
            unapplied=chat.unapplied(),
        )
        await _record(
            session,
            actor=actor,
            inputs=chat_inputs(request),
            outputs=sha256_hex(text.encode("utf-8")),
            started=started,
            refs={"operation": "chat", "model": request.model, **chat.refs()},
            run=run,
        )
        _logged("chat", request.model, chat.kind, "ok", started)
        return result

    @asynccontextmanager
    async def stream(
        self,
        session: AsyncSession,
        request: ChatRequest,
        *,
        actor: str,
        run: uuid.UUID | None = None,
    ) -> AsyncGenerator[ChatStream]:
        """A chat answer as it is written. Leaving the block, or a cancellation, closes the
        request so the server stops. A block that ends without an error is recorded, `stopped`
        when it was left early; a failed one records nothing."""
        started = time.monotonic()
        try:
            async with self._chat(request, hold=False) as chat:
                stream = ChatStream(chat)
                yield stream
        except ModelError as error:
            _logged("chat.stream", request.model, self.kind, _outcome(error), started)
            raise
        if stream.error is not None:
            _logged("chat.stream", request.model, self.kind, _outcome(stream.error), started)
            return
        stream.finish_reason, stream.usage = chat.finish_reason, chat.usage()
        stream.unapplied = chat.unapplied()
        await _record(
            session,
            actor=actor,
            inputs=chat_inputs(request),
            outputs=sha256_hex("".join(chat.answer).encode("utf-8")),
            started=started,
            refs={"operation": "chat.stream", "model": request.model, **chat.refs()},
            run=run,
        )
        _logged("chat.stream", request.model, chat.kind, "ok", started)

    async def _embed(
        self, request: EmbedRequest
    ) -> tuple[tuple[tuple[float, ...], ...], Usage, ServerKind]:
        deadline = anyio.current_time() + self._timeout
        with _within(self._timeout):
            server = await self._ready(deadline)
            info = await self._info(server, request.model, deadline)
        if info.embedding is False:
            raise ModelUnsupported("no_embeddings")
        vectors: list[tuple[float, ...]] = []
        counts: list[int | None] = []
        for start in range(0, len(request.texts), EMBED_BATCH):
            batch = request.texts[start : start + EMBED_BATCH]
            deadline = anyio.current_time() + self._timeout
            with _within(self._timeout):
                async with self._limit:
                    try:
                        found, prompt = await server.embed(request.model, batch, deadline=deadline)
                    except ModelUnsupported as error:
                        raise await self._not_found(
                            server, request.model, error, deadline
                        ) from None
            vectors.extend(found)
            counts.append(prompt)
        if all(counts):  # zero or missing counts are no report (design D34)
            usage = Usage(sum(count or 0 for count in counts), 0, True)
        else:
            usage = Usage(
                _estimate(sum(len(text.encode("utf-8")) for text in request.texts)), 0, False
            )
        return _checked(vectors, info), usage, server.kind

    async def embed(
        self, session: AsyncSession, request: EmbedRequest, *, actor: str
    ) -> EmbedResult:
        """Unit-length vectors for the texts, in their order, in batches of 32. Recorded in
        `session`, which the caller commits."""
        started = time.monotonic()
        try:
            vectors, usage, kind = await self._embed(request)
        except ModelError as error:
            _logged("embed", request.model, self.kind, _outcome(error), started)
            raise
        await _record(
            session,
            actor=actor,
            inputs=embed_inputs(request),
            outputs=vectors_sha256(vectors),
            started=started,
            refs={
                "operation": "embed",
                "model": request.model,
                "server_kind": kind,
                "inputs": str(len(request.texts)),
                "prompt_tokens": str(usage.prompt_tokens),
                "usage": "reported" if usage.reported else "estimated",
            },
        )
        _logged("embed", request.model, kind, "ok", started)
        return EmbedResult(request.model, vectors, usage)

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
