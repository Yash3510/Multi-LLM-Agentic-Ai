import hashlib
import json
import logging
import math
import uuid
from collections.abc import AsyncIterator

import anyio
import httpx
import pytest

from fource.db import Database
from fource.ledger import Entry, EntryType, read_entries
from fource.models import (
    ChatRequest,
    Gateway,
    Image,
    Message,
    ModelContextExceeded,
    ModelError,
    ModelFailed,
    ModelTimeout,
    ModelUnsupported,
    ServerKind,
    Usage,
    chat_inputs,
)
from fource.models.link import Link

pytestmark = pytest.mark.anyio
BASE = "http://models.test:8080/v1"
KEY = "model-key-value"
PROMPT = "a private prompt"
ANSWER = "A private answer."
ACTOR = "user:0190a0b1-0000-7000-8000-00000000000a"
REQUEST = ChatRequest(model="chat-model", messages=(Message("user", PROMPT),), max_tokens=64)


def test_the_request_hash_covers_what_was_set_and_nothing_else() -> None:
    plain = ChatRequest(model="chat-model", messages=(Message("user", PROMPT),), max_tokens=64)
    assert chat_inputs(plain) == chat_inputs(REQUEST)
    form: dict[str, object] = {
        "model": "chat-model",
        "messages": [{"role": "user", "text": PROMPT, "images": []}],
        "max_tokens": 64,
        "allow_thinking": True,
    }
    canonical = json.dumps(form, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert chat_inputs(plain) == hashlib.sha256(canonical.encode()).hexdigest()
    warmer = ChatRequest(
        model="chat-model", messages=plain.messages, max_tokens=64, temperature=0.5
    )
    assert chat_inputs(warmer) != chat_inputs(plain)


# Each kind's lists, in the shapes the adapters' own tests replay; ids are neutral.
LISTS: dict[ServerKind, dict[str, object]] = {
    "llamacpp": {
        "/v1/models": {"models": [], "data": [{"id": "chat-model", "meta": {"n_ctx": 4096}}]},
        "/props": {"modalities": {"vision": False}},
    },
    "vllm": {"/v1/models": {"data": [{"id": "chat-model", "max_model_len": 4096}]}},
    "lmstudio": {
        "/v1/models": {"data": [{"id": "chat-model"}]},
        "/api/v1/models": {
            "models": [
                {
                    "type": "llm",
                    "key": "chat-model",
                    "loaded_instances": [{"id": "chat-model", "config": {"context_length": 4096}}],
                    "capabilities": {"vision": True},
                }
            ]
        },
    },
    "generic": {"/v1/models": {"data": [{"id": "chat-model", "max_model_len": 4096}]}},
    "ollama": {
        "/api/tags": {
            "models": [
                {"name": "chat-model:latest", "capabilities": ["completion", "thinking"]},
                {"name": "vision-model:latest", "capabilities": ["completion", "vision"]},
                {"name": "embed-model:latest", "capabilities": ["embedding"]},
                {"name": "big-model:cloud", "capabilities": ["completion"]},
            ]
        },
        "/api/ps": {"models": [{"name": "chat-model:latest", "context_length": 4096}]},
    },
}


def answer(
    kind: ServerKind,
    text: str = ANSWER,
    thinking: str = "",
    *,
    finish: object = "stop",
    usage: tuple[int, int] | None = (12, 4),
) -> httpx.Response:
    """A streamed answer as `kind`'s server sends it: thinking, then text, then the end."""
    if kind == "ollama":
        lines: list[object] = [
            {"message": {"role": "assistant", "thinking": thinking, "content": ""}}
        ]
        lines.append({"message": {"role": "assistant", "content": text}, "done": False})
        done: dict[str, object] = {"message": {"content": ""}, "done": True, "done_reason": finish}
        if usage is not None:
            done |= {"prompt_eval_count": usage[0], "eval_count": usage[1]}
        lines.append(done)
        return httpx.Response(200, content=b"".join(json.dumps(x).encode() + b"\n" for x in lines))
    field = "reasoning" if kind == "vllm" else "reasoning_content"
    events: list[object] = [
        {"choices": [{"delta": {field: thinking}}]},
        {"choices": [{"delta": {"content": text}}]},
        {"choices": [{"delta": {}, "finish_reason": finish}]},
    ]
    if usage is not None:
        events.append(
            {"choices": [], "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1]}}
        )
    body = b"".join(b"data: " + json.dumps(event).encode() + b"\n\n" for event in events)
    return httpx.Response(200, content=body + b"data: [DONE]\n\n")


class Fake:
    """A model server of one kind: its lists for GETs, and the next scripted answer for each
    POST; every request is kept."""

    def __init__(self, kind: ServerKind, *answers: httpx.Response) -> None:
        self.kind: ServerKind = kind
        self.answers = list(answers)
        self.lists = dict(LISTS[kind])
        self.requests = list[httpx.Request]()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "GET":
            if request.url.path not in self.lists:
                return httpx.Response(404, text="404 page not found")
            return httpx.Response(200, json=self.lists[request.url.path])
        return self.answers.pop(0)

    @property
    def posts(self) -> list[httpx.Request]:
        return [request for request in self.requests if request.method == "POST"]

    def gateway(self, *, timeout: float = 5.0, concurrency: int = 4) -> Gateway:
        link = Link(BASE, api_key=KEY, transport=httpx.MockTransport(self), pause=0.01)
        return Gateway(link, kind=self.kind, timeout=timeout, concurrency=concurrency)


async def entries(database: Database, org: uuid.UUID) -> list[Entry]:
    async with database.org_session(org) as session:
        return [entry async for entry in read_entries(session)]


async def test_a_chat_is_recorded_with_hashes_only(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], caplog: pytest.LogCaptureFixture
) -> None:
    database, first, _ = orgs
    caplog.set_level(logging.INFO, logger="fource.models")
    fake = Fake("llamacpp", answer("llamacpp", thinking="Let me see."))
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert (result.model, result.text, result.thinking) == ("chat-model", ANSWER, "Let me see.")
    assert (result.finish_reason, result.usage, result.unapplied) == (
        "stop",
        Usage(12, 4, True),
        (),
    )
    (entry,) = await entries(database, first)
    assert (entry.type, entry.actor) == (EntryType.MODEL_CALL, ACTOR)
    assert entry.inputs_sha256 == chat_inputs(REQUEST)
    assert entry.outputs_sha256 == hashlib.sha256(ANSWER.encode()).hexdigest()  # no thinking
    refs = dict(entry.refs)
    assert refs.pop("duration_ms").isdigit()
    assert refs == {
        "operation": "chat",
        "model": "chat-model",
        "server_kind": "llamacpp",
        "finish_reason": "stop",
        "prompt_tokens": "12",
        "completion_tokens": "4",
        "usage": "reported",
    }
    shown = json.dumps(entry.to_dict()) + caplog.text
    for private in (PROMPT, ANSWER, "Let me see", KEY, BASE, "models.test"):
        assert private not in shown
    assert "model call chat chat-model on llamacpp: ok in" in caplog.text


async def test_a_call_made_for_a_run_names_it_in_model_call(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    streamed = httpx.Response(200, stream=Paced(events(ANSWER)))
    gateway = Fake("vllm", streamed, answer("vllm"), answer("vllm")).gateway()
    run = uuid.uuid4()
    async with database.org_session(first) as session:
        async with gateway.stream(session, REQUEST, actor=ACTOR, run=run) as stream:
            assert [chunk.text async for chunk in stream] == [ANSWER]
        await gateway.complete(session, REQUEST, actor=ACTOR, run=run)
        await gateway.complete(session, REQUEST, actor=ACTOR)  # made for no run
    found = await entries(database, first)
    assert [entry.run for entry in found] == [str(run), str(run), None]
    for entry in found:  # the run is a field of its own: no ref or hash changes with it
        assert entry.refs.keys() == found[2].refs.keys()
        assert (entry.inputs_sha256, entry.outputs_sha256) == (
            chat_inputs(REQUEST),
            hashlib.sha256(ANSWER.encode()).hexdigest(),
        )


async def test_a_failed_call_records_nothing_and_logs_only_its_class(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], caplog: pytest.LogCaptureFixture
) -> None:
    database, first, _ = orgs
    caplog.set_level(logging.DEBUG)
    echo = httpx.Response(500, json={"error": {"message": f"failed on: {PROMPT}"}})
    fake = Fake("llamacpp", echo)
    async with database.org_session(first) as session:
        with pytest.raises(ModelFailed) as failed:
            await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert await entries(database, first) == []
    assert "model call chat chat-model on llamacpp: model_failed (failed) in" in caplog.text
    error: ModelError = failed.value
    for private in (PROMPT, KEY, BASE, "models.test"):
        assert private not in caplog.text + error.message


async def test_an_answer_with_half_a_character_is_a_failed_call(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], caplog: pytest.LogCaptureFixture
) -> None:
    database, first, _ = orgs
    caplog.set_level(logging.INFO, logger="fource.models")
    fake = Fake("llamacpp", answer("llamacpp", "half \ud83d"))  # one surrogate of a pair
    async with database.org_session(first) as session:
        with pytest.raises(ModelFailed) as failed:
            await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert failed.value.reason == "unreadable"
    assert await entries(database, first) == []
    assert "model call chat chat-model on llamacpp: model_failed (unreadable) in" in caplog.text


@pytest.mark.parametrize("kind", ["llamacpp", "ollama", "vllm", "lmstudio", "generic"])
async def test_one_request_and_answer_hash_alike_on_every_server(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind
) -> None:
    database, first, _ = orgs
    fake = Fake(kind, answer(kind, thinking="Hmm."))
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    (entry,) = await entries(database, first)
    assert (result.text, result.thinking) == (ANSWER, "Hmm.")
    assert (entry.inputs_sha256, entry.outputs_sha256) == (
        chat_inputs(REQUEST),
        hashlib.sha256(ANSWER.encode()).hexdigest(),
    )
    assert entry.refs["server_kind"] == kind


async def test_ollama_serves_a_name_without_a_tag_as_latest(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("ollama", answer("ollama"))
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert result.model == "chat-model"  # the requested id is what is recorded
    assert json.loads(fake.posts[0].read())["model"] == "chat-model"


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        ("vllm", "<think>Let me see.</think>It is 4."),  # vLLM without a reasoning parser
        ("generic", "Let me see.</think>\n\nIt is 4."),  # the template opened the block
    ],
)
async def test_thinking_in_the_text_is_kept_apart_from_the_answer(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind, text: str
) -> None:
    database, first, _ = orgs
    fake = Fake(kind, answer(kind, text))
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert (result.text, result.thinking, result.unapplied) == ("It is 4.", "Let me see.", ())
    (entry,) = await entries(database, first)
    assert entry.outputs_sha256 == hashlib.sha256(b"It is 4.").hexdigest()


async def test_thinking_that_came_although_switched_off_is_named(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("llamacpp", answer("llamacpp", "It is 4.", "Let me see."))
    quiet = ChatRequest(
        model="chat-model", messages=REQUEST.messages, max_tokens=64, allow_thinking=False
    )
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, quiet, actor=ACTOR)
    sent = json.loads(fake.posts[0].read())
    assert sent["chat_template_kwargs"] == {"enable_thinking": False}  # the switch was sent
    assert (result.thinking, result.unapplied) == ("Let me see.", ("thinking",))
    (entry,) = await entries(database, first)
    assert entry.refs["unapplied"] == "thinking"


@pytest.mark.parametrize(("kind", "usage"), [("generic", None), ("lmstudio", (0, 0))])
async def test_counts_the_server_did_not_report_are_estimated(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind, usage: tuple[int, int] | None
) -> None:
    database, first, _ = orgs
    fake = Fake(kind, answer(kind, usage=usage))
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    expected = Usage(math.ceil(len(PROMPT) / 4), math.ceil(len(ANSWER) / 4), reported=False)
    assert result.usage == expected
    (entry,) = await entries(database, first)
    assert entry.refs["usage"] == "estimated"


@pytest.mark.parametrize("finish", ["tool_calls", "stop\u0000", 7, None])
async def test_a_finish_reason_of_its_own_is_recorded_as_other(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], finish: object
) -> None:
    database, first, _ = orgs
    kind: ServerKind = "ollama" if finish is None else "vllm"  # Ollama ends with done, no reason
    fake = Fake(kind, answer(kind, finish=finish))
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    (entry,) = await entries(database, first)
    assert result.finish_reason == entry.refs["finish_reason"] == "other"


GIF = b"GIF89a" + b"\x00" * 8
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 8


@pytest.mark.parametrize(
    ("kind", "request_", "reason"),
    [
        (
            "vllm",
            ChatRequest(model="other-model", messages=REQUEST.messages, max_tokens=8),
            "not_served",
        ),
        (
            "ollama",
            ChatRequest(model="big-model:cloud", messages=REQUEST.messages, max_tokens=8),
            "remote",
        ),
        (
            "ollama",
            ChatRequest(model="embed-model", messages=REQUEST.messages, max_tokens=8),
            "no_chat",
        ),
        (
            "llamacpp",
            ChatRequest(
                model="chat-model",
                messages=(Message("user", "?", (Image("image/gif", GIF),)),),
                max_tokens=8,
            ),
            "no_vision",
        ),
        (
            "ollama",
            ChatRequest(
                model="vision-model",
                messages=(Message("user", "?", (Image("image/gif", GIF),)),),
                max_tokens=8,
            ),
            "image_type",
        ),
        (
            "lmstudio",
            ChatRequest(
                model="chat-model",
                messages=(Message("user", "?", (Image("image/webp", WEBP),)),),
                max_tokens=8,
            ),
            "image_type",
        ),
    ],
)
async def test_what_the_list_rules_out_is_refused_before_sending(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
    kind: ServerKind,
    request_: ChatRequest,
    reason: str,
) -> None:
    database, first, _ = orgs
    fake = Fake(kind)
    async with database.org_session(first) as session:
        with pytest.raises(ModelUnsupported) as refused:
            await fake.gateway().complete(session, request_, actor=ACTOR)
    assert (refused.value.reason, fake.posts) == (reason, [])
    assert "-model" not in refused.value.message  # a message never names a model
    assert await entries(database, first) == []


async def test_an_unlisted_id_is_looked_up_once_more_before_it_is_refused(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("vllm")
    unknown = ChatRequest(model="new-model", messages=REQUEST.messages, max_tokens=8)
    async with database.org_session(first) as session:
        with pytest.raises(ModelUnsupported):
            await fake.gateway().complete(session, unknown, actor=ACTOR)
    assert [request.url.path for request in fake.requests] == ["/v1/models", "/v1/models"]


# A request whose text is far longer than 8 bytes for each of the 258 prompt tokens a server
# that cut it reports (design D31; L2.m's case: 258 tokens for about 2,115 tokens' worth).
LONG = ChatRequest(
    model="chat-model",
    messages=(Message("user", "A sentence about the facts. " * 600),),
    max_tokens=64,
)


async def test_a_prompt_the_server_cut_is_refused_where_it_can_cut_silently(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("generic", answer("generic", usage=(258, 4)))
    async with database.org_session(first) as session:
        with pytest.raises(ModelContextExceeded) as refused:
            await fake.gateway().complete(session, LONG, actor=ACTOR)
    assert (refused.value.reason, refused.value.prompt_tokens) == ("cut", 258)
    assert await entries(database, first) == []


@pytest.mark.parametrize("kind", ["ollama", "vllm"])
async def test_dense_text_passes_where_the_server_refuses_what_does_not_fit(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind
) -> None:
    database, first, _ = orgs
    fake = Fake(kind, answer(kind, usage=(258, 4)))  # no floor where a server can't cut
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, LONG, actor=ACTOR)
    assert result.usage == Usage(258, 4, True)


@pytest.mark.parametrize("kind", ["llamacpp", "ollama"])
async def test_an_answer_that_ran_past_the_context_is_refused(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], kind: ServerKind
) -> None:
    database, first, _ = orgs
    fake = Fake(kind, answer(kind, usage=(4000, 200)))  # 4,200 tokens in a context of 4,096
    async with database.org_session(first) as session:
        with pytest.raises(ModelContextExceeded) as refused:
            await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert (refused.value.reason, refused.value.context_tokens) == ("shifted", 4096)
    assert await entries(database, first) == []


@pytest.mark.parametrize(("listed", "error"), [(True, ModelFailed), (False, ModelUnsupported)])
async def test_a_404_means_not_served_only_when_the_list_no_longer_has_the_id(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], listed: bool, error: type[ModelError]
) -> None:
    database, first, _ = orgs
    fake = Fake("generic", httpx.Response(404, json={"detail": "internal error"}))
    gateway = fake.gateway()
    async with database.org_session(first) as session:
        await gateway.models()  # the list is fetched and kept
        if not listed:
            fake.lists["/v1/models"] = {"data": []}
        with pytest.raises(error):
            await gateway.complete(session, REQUEST, actor=ACTOR)
    paths = [request.url.path for request in fake.requests]
    assert paths == ["/v1/models", "/v1/chat/completions", "/v1/models"]


@pytest.mark.parametrize(
    ("kind", "status", "said", "reason"),
    [
        ("vllm", 404, "internal error", "not_served"),
        ("ollama", 404, "internal error", "not_served"),
        ("generic", 400, "image input is not supported", "no_vision"),
    ],
)
async def test_any_other_refusal_is_not_checked_against_the_list(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
    kind: ServerKind,
    status: int,
    said: str,
    reason: str,
) -> None:
    database, first, _ = orgs
    fake = Fake(kind, httpx.Response(status, json={"error": said}))
    async with database.org_session(first) as session:
        with pytest.raises(ModelUnsupported) as refused:
            await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert refused.value.reason == reason
    assert fake.posts == fake.requests[-1:]  # the list is not fetched again after the chat


async def test_no_shift_is_looked_for_where_the_server_does_not_shift(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("vllm", answer("vllm", usage=(4000, 200)))  # 4,200 tokens in a context of 4,096
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert result.usage == Usage(4000, 200, True)


async def test_counts_exactly_at_the_floor_and_at_the_context_pass(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("generic", answer("generic", usage=(100, 3996)))  # 4,096 in all
    full = ChatRequest(  # 800 bytes of text: 8 for each of the 100 prompt tokens
        model="chat-model", messages=(Message("user", "x" * 800),), max_tokens=4096
    )
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, full, actor=ACTOR)
    assert result.usage == Usage(100, 3996, True)


async def test_an_image_is_sent_when_the_list_does_not_say_whether_the_model_reads_it(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("generic", answer("generic"))  # its list says nothing about vision
    png = Image("image/png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 8)
    seen = ChatRequest(model="chat-model", messages=(Message("user", "?", (png,)),), max_tokens=8)
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, seen, actor=ACTOR)
    assert (result.text, len(fake.posts)) == (ANSWER, 1)


async def test_thinking_already_named_as_not_applied_is_named_once(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("generic", answer("generic", thinking="Let me see."))  # no switch to send
    quiet = ChatRequest(
        model="chat-model", messages=REQUEST.messages, max_tokens=64, allow_thinking=False
    )
    async with database.org_session(first) as session:
        result = await fake.gateway().complete(session, quiet, actor=ACTOR)
    assert (result.thinking, result.unapplied) == ("Let me see.", ("thinking",))


class Paced(httpx.AsyncByteStream):
    """An answer written piece by piece: `first` seconds before the first, `gap` between the
    others. Notes when it is closed, which is what makes a server stop writing."""

    def __init__(self, pieces: list[bytes], *, first: float = 0.0, gap: float = 0.0) -> None:
        self.pieces, self.first, self.gap = pieces, first, gap
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        await anyio.sleep(self.first)
        for number, piece in enumerate(self.pieces):
            if number:
                await anyio.sleep(self.gap)
            yield piece

    async def aclose(self) -> None:
        self.closed = True


def events(*texts: str, usage: tuple[int, int] = (12, 4)) -> list[bytes]:
    """An OpenAI-compatible answer as separate events: the texts, its end, usage, [DONE]."""
    ending: list[object] = [
        {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1]}},
    ]
    sent: list[object] = [{"choices": [{"delta": {"content": text}}]} for text in texts]
    sent += ending
    return [b"data: " + json.dumps(event).encode() + b"\n\n" for event in sent] + [
        b"data: [DONE]\n\n"
    ]


async def test_a_stream_gives_its_pieces_and_is_recorded_when_its_block_ends(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("vllm", httpx.Response(200, stream=Paced(events("It ", "is ", "4."))))
    async with database.org_session(first) as session:
        async with fake.gateway().stream(session, REQUEST, actor=ACTOR) as stream:
            assert [chunk.text async for chunk in stream] == ["It ", "is ", "4."]
    assert (stream.finish_reason, stream.usage, stream.failed) == (
        "stop",
        Usage(12, 4, True),
        False,
    )
    (entry,) = await entries(database, first)
    assert (entry.refs["operation"], entry.refs["finish_reason"]) == ("chat.stream", "stop")
    assert entry.outputs_sha256 == hashlib.sha256(b"It is 4.").hexdigest()


async def test_leaving_a_stream_early_stops_the_server_and_records_what_was_read(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    body = Paced(events("It ", "is ", "4."))
    fake = Fake("vllm", httpx.Response(200, stream=body))
    async with database.org_session(first) as session:
        async with fake.gateway().stream(session, REQUEST, actor=ACTOR) as stream:
            async for _ in stream:
                break
    assert body.closed
    assert (stream.finish_reason, stream.usage and stream.usage.reported) == ("stopped", False)
    (entry,) = await entries(database, first)
    assert entry.refs["finish_reason"] == "stopped"
    assert entry.outputs_sha256 == hashlib.sha256(b"It ").hexdigest()


async def test_a_stream_cancelled_inside_its_block_is_recorded_as_stopped(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    body = Paced(events("It ", "is ", "4."), gap=1.0)  # cancelled in the wait for the next one
    fake = Fake("vllm", httpx.Response(200, stream=body))
    received: list[str] = []
    async with database.org_session(first) as session:
        async with fake.gateway().stream(session, REQUEST, actor=ACTOR) as stream:
            with anyio.CancelScope() as reading:
                async for chunk in stream:
                    received.append(chunk.text)
                    reading.cancel()
    assert (received, body.closed, stream.finish_reason) == (["It "], True, "stopped")
    (entry,) = await entries(database, first)
    assert entry.refs["finish_reason"] == "stopped"
    assert entry.outputs_sha256 == hashlib.sha256(b"It ").hexdigest()


async def test_a_cancellation_that_leaves_a_stream_s_block_records_nothing(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    body = Paced(events("It ", "is ", "4."), gap=1.0)
    fake = Fake("vllm", httpx.Response(200, stream=body))
    received: list[str] = []
    async with database.org_session(first) as session:
        with anyio.CancelScope() as around:
            async with fake.gateway().stream(session, REQUEST, actor=ACTOR) as stream:
                async for chunk in stream:
                    received.append(chunk.text)
                    around.cancel()
    assert (received, body.closed) == (["It "], True)
    assert await entries(database, first) == []


async def test_a_stream_that_failed_records_nothing_even_when_the_error_was_caught(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    broken = events("It ")[:1] + [
        b'data: {"error": {"message": "failed"}}\n\n',
        b"data: [DONE]\n\n",
    ]
    fake = Fake("vllm", httpx.Response(200, stream=Paced(broken)))
    received: list[str] = []
    async with database.org_session(first) as session:
        async with fake.gateway().stream(session, REQUEST, actor=ACTOR) as stream:
            with pytest.raises(ModelFailed):
                async for chunk in stream:
                    received.append(chunk.text)
    assert (received, stream.failed) == (["It "], True)
    assert stream.error is not None and stream.error.reason == "error_event"
    assert await entries(database, first) == []


async def test_a_check_on_a_stream_s_last_event_fails_it_after_the_text_arrived(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    cut = Paced(events("A wrong ", "answer.", usage=(258, 4)))
    fake = Fake("generic", httpx.Response(200, stream=cut))
    received: list[str] = []
    async with database.org_session(first) as session:
        async with fake.gateway().stream(session, LONG, actor=ACTOR) as stream:
            with pytest.raises(ModelContextExceeded):
                async for chunk in stream:
                    received.append(chunk.text)  # provisional until the block ends well
    assert (received, stream.failed) == (["A wrong ", "answer."], True)
    assert await entries(database, first) == []


async def test_a_stream_names_thinking_it_could_not_take_out(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    opened = Paced(events("Let me see.</think>", "\n\nIt is 4."))  # the template opened it
    fake = Fake("generic", httpx.Response(200, stream=opened))
    async with database.org_session(first) as session:
        async with fake.gateway().stream(session, REQUEST, actor=ACTOR) as stream:
            text = "".join([chunk.text async for chunk in stream])
    assert (text, stream.unapplied) == ("Let me see.</think>\n\nIt is 4.", ("thinking",))
    (entry,) = await entries(database, first)
    assert entry.refs["unapplied"] == "thinking"


async def test_a_stream_writes_one_line_and_a_block_that_raises_records_nothing(
    orgs: tuple[Database, uuid.UUID, uuid.UUID], caplog: pytest.LogCaptureFixture
) -> None:
    database, first, _ = orgs
    caplog.set_level(logging.INFO, logger="fource.models")
    body = Paced(events("It ", "is ", "4."))
    refused = httpx.Response(500, text="failed")
    fake = Fake("vllm", answer("vllm"), refused, httpx.Response(200, stream=body))
    gateway = fake.gateway()
    async with database.org_session(first) as session:
        async with gateway.stream(session, REQUEST, actor=ACTOR) as stream:
            assert [chunk.text async for chunk in stream] == [ANSWER]
        with pytest.raises(ModelFailed):  # refused before the block is entered
            async with gateway.stream(session, REQUEST, actor=ACTOR):
                pytest.fail("a refused chat has no stream")
        with pytest.raises(RuntimeError):  # the caller's own error
            async with gateway.stream(session, REQUEST, actor=ACTOR) as stream:
                async for _ in stream:
                    raise RuntimeError("the reader failed")
    assert body.closed
    assert len(await entries(database, first)) == 1
    lines = [record.getMessage().rsplit(" in ", 1)[0] for record in caplog.records]
    assert lines == [
        "model call chat.stream chat-model on vllm: ok",
        "model call chat.stream chat-model on vllm: model_failed (failed)",
    ]


async def test_the_first_event_must_come_within_the_time_limit(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    late = Paced(events("It is 4."), first=5.0)
    fake = Fake("vllm", httpx.Response(200, stream=late))
    async with database.org_session(first) as session:
        with pytest.raises(ModelTimeout):
            await fake.gateway(timeout=0.3).complete(session, REQUEST, actor=ACTOR)
    assert late.closed
    assert await entries(database, first) == []


async def test_the_first_event_has_only_what_the_set_up_left_of_the_limit(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    late = Paced(events("It is 4."), first=0.6)
    fake = Fake("vllm", httpx.Response(200, stream=late))

    async def slow_list(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            await anyio.sleep(0.6)
        return fake(request)

    link = Link(BASE, api_key=KEY, transport=httpx.MockTransport(slow_list))
    async with database.org_session(first) as session:
        with pytest.raises(ModelTimeout):  # 1.2 s in all, neither wait over 1 s alone
            await Gateway(link, kind="vllm", timeout=1.0).complete(session, REQUEST, actor=ACTOR)


async def test_keep_alive_lines_are_no_progress(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    pings = Paced([b": ping\n\n"] * 100, gap=0.05)  # five seconds of keep-alives, no answer
    fake = Fake("vllm", httpx.Response(200, stream=pings))
    async with database.org_session(first) as session:
        with pytest.raises(ModelTimeout):  # not ModelFailed: the limit came first
            await fake.gateway(timeout=0.5).complete(session, REQUEST, actor=ACTOR)


async def test_an_answer_that_keeps_coming_is_never_cut_by_the_time_limit(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    steady = Paced(events(*["word "] * 20), gap=0.1)  # 2 s in all, 0.1 s between pieces
    fake = Fake("vllm", httpx.Response(200, stream=steady))
    async with database.org_session(first) as session:
        result = await fake.gateway(timeout=1.0).complete(session, REQUEST, actor=ACTOR)
    assert result.text == "word " * 20


async def test_thinking_is_progress_like_text(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    thought = {"choices": [{"delta": {"reasoning": "hm "}}]}
    pieces = [b"data: " + json.dumps(thought).encode() + b"\n\n"] * 20 + events("4.")
    fake = Fake("vllm", httpx.Response(200, stream=Paced(pieces, gap=0.1)))  # 2 s of thinking
    async with database.org_session(first) as session:
        result = await fake.gateway(timeout=1.0).complete(session, REQUEST, actor=ACTOR)
    assert (result.text, result.thinking) == ("4.", "hm " * 20)


async def test_the_time_a_reader_takes_over_a_piece_does_not_count(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("vllm", httpx.Response(200, stream=Paced(events("It ", "is ", "4."))))
    received: list[str] = []
    async with database.org_session(first) as session:
        async with fake.gateway(timeout=0.5).stream(session, REQUEST, actor=ACTOR) as stream:
            async for chunk in stream:
                received.append(chunk.text)
                await anyio.sleep(0.6)  # longer than the limit, over each piece
    assert received == ["It ", "is ", "4."]


async def test_requests_in_flight_are_capped_and_waiting_counts_against_the_limit(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("vllm", answer("vllm"), answer("vllm"))
    gateway = fake.gateway(timeout=0.5, concurrency=1)
    async with database.org_session(first) as session:
        async with gateway.stream(session, REQUEST, actor=ACTOR) as stream:
            async with database.org_session(first) as other:
                with pytest.raises(ModelTimeout):
                    await gateway.complete(other, REQUEST, actor=ACTOR)
            assert len(fake.posts) == 1  # the second chat was never sent
            assert [chunk.text async for chunk in stream] == [ANSWER]
        await gateway.complete(session, REQUEST, actor=ACTOR)  # free again
    assert len(fake.posts) == 2


async def test_a_failed_call_gives_its_place_back(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    fake = Fake("vllm", httpx.Response(500, text="failed"), answer("vllm"))
    gateway = fake.gateway(timeout=0.5, concurrency=1)
    async with database.org_session(first) as session:
        with pytest.raises(ModelFailed):
            await gateway.complete(session, REQUEST, actor=ACTOR)
        result = await gateway.complete(session, REQUEST, actor=ACTOR)
    assert result.text == ANSWER


async def test_a_cancelled_call_closes_the_answer_and_records_nothing(
    orgs: tuple[Database, uuid.UUID, uuid.UUID],
) -> None:
    database, first, _ = orgs
    endless = Paced(events(*["word "] * 1000), gap=0.05)
    fake = Fake("vllm", httpx.Response(200, stream=endless))
    async with database.org_session(first) as session:
        with anyio.move_on_after(0.3):
            await fake.gateway().complete(session, REQUEST, actor=ACTOR)
    assert endless.closed
    assert await entries(database, first) == []
