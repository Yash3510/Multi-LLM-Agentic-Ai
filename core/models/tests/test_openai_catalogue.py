import json
from collections.abc import Mapping

import anyio
import httpx
import pytest

from fource.models import ModelFailed, ModelInfo, ModelUnsupported, ServerKind
from fource.models.link import Link
from fource.models.openai_api import OpenAICompatible
from fource.models.profiles import PROFILES

pytestmark = pytest.mark.anyio
type Route = tuple[int, object]  # a status and a JSON body (bytes are sent as they are)
LLAMA_META = {"n_ctx": 14848, "n_ctx_train": 40960, "n_embd": 1024}
INSTANCE: dict[str, Route] = {
    "/v1/models": (200, {"models": [{}], "data": [{"id": "chat-model", "meta": LLAMA_META}]}),
    "/props": (200, {"modalities": {"vision": False}, "total_slots": 4}),
}
ROUTER: dict[str, Route] = {
    "/v1/models": (
        200,
        {
            "data": [
                {
                    "id": "chat-model",
                    "status": {"value": "loaded"},
                    "meta": {**LLAMA_META, "n_ctx": 2048},
                    "context_length": 40960,  # the trained length, not what a request gets
                },
                {"id": "embed-model", "status": {"value": "unloaded"}, "context_length": 512},
            ]
        },
    )
}
LMSTUDIO: dict[str, Route] = {
    "/v1/models": (
        200,
        {
            "data": [
                {"id": i}
                for i in ("chat-model", "chat-model:2", "embed-model", "switchable", "plain", "x")
            ]
        },
    ),
    "/api/v1/models": (
        200,
        {
            "models": [
                {
                    "type": "llm",
                    "key": "chat-model",
                    "loaded_instances": [
                        {"id": "chat-model", "config": {"context_length": 4096}},
                        {"id": "chat-model:2", "config": {"context_length": 8192, "parallel": 4}},
                    ],
                    "max_context_length": 262144,
                    "capabilities": {"vision": True, "reasoning": {"allowed_options": ["on"]}},
                },
                {"type": "embedding", "key": "embed-model", "loaded_instances": []},
                {
                    "type": "llm",
                    "key": "switchable",
                    "capabilities": {"reasoning": {"allowed_options": ["off", "on"]}},
                },
                {"type": "llm", "key": "plain", "capabilities": {"vision": False}},
            ]
        },
    ),
}


def server(kind: ServerKind, routes: Mapping[str, Route]) -> tuple[OpenAICompatible, list[str]]:
    """An adapter for a server answering from `routes`, and the paths it was asked for."""
    seen = list[str]()

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        status, body = routes.get(request.url.path, (404, b"File Not Found"))
        if isinstance(body, bytes):
            return httpx.Response(status, content=body)
        return httpx.Response(status, json=body)

    link = Link("http://models.test/v1", transport=httpx.MockTransport(answer))
    return OpenAICompatible(link, PROFILES[kind]), seen


async def listed(kind: ServerKind, routes: Mapping[str, Route]) -> tuple[ModelInfo, ...]:
    adapter, _ = server(kind, routes)
    return (await adapter.catalogue(deadline=anyio.current_time() + 5)).models


async def test_llama_cpp_gives_the_context_a_request_gets_and_an_instance_its_vision() -> None:
    assert await listed("llamacpp", INSTANCE) == (
        ModelInfo(
            "chat-model", context_tokens=14848, embedding_length=1024, vision=False, loaded=True
        ),
    )
    adapter, seen = server("llamacpp", ROUTER)
    assert (await adapter.catalogue(deadline=anyio.current_time() + 5)).models == (
        ModelInfo("chat-model", context_tokens=2048, embedding_length=1024, loaded=True),
        ModelInfo("embed-model", loaded=False),
    )
    assert seen == ["/v1/models"]  # the router's /props speaks for no one model


async def test_a_model_named_by_its_file_path_refuses_the_whole_list() -> None:
    path = {"/v1/models": (200, {"models": [], "data": [{"id": "/models/chat-model.gguf"}]})}
    with pytest.raises(ModelUnsupported) as refused:
        await listed("llamacpp", path)
    assert refused.value.reason == "unnamed" and "/models" not in refused.value.message


async def test_vllm_and_a_generic_server_give_their_max_model_len() -> None:
    vllm = {"/v1/models": (200, {"data": [{"id": "chat-model", "max_model_len": 4096}]})}
    assert await listed("vllm", vllm) == (ModelInfo("chat-model", 4096, loaded=True),)
    other = {"/v1/models": (200, {"data": [{"id": "a", "max_model_len": 8192}, {"id": "b"}]})}
    assert await listed("generic", other) == (ModelInfo("a", 8192), ModelInfo("b"))


async def test_lm_studio_s_own_list_gives_contexts_and_capabilities() -> None:
    assert await listed("lmstudio", LMSTUDIO) == (
        ModelInfo(
            "chat-model",  # also the model's key: the loaded instance's id wins
            context_tokens=4096,
            vision=True,
            embedding=False,
            thinking=True,
            thinking_off=False,
            loaded=True,
        ),
        ModelInfo(
            "chat-model:2",  # matched on the loaded instance's id: its context, not 4096
            context_tokens=8192,
            vision=True,
            embedding=False,
            thinking=True,
            thinking_off=False,  # its reasoning allows only "on"
            loaded=True,
        ),
        ModelInfo("embed-model", embedding=True, loaded=False),  # matched on its key
        ModelInfo("switchable", embedding=False, thinking=True, thinking_off=True, loaded=False),
        ModelInfo("plain", vision=False, embedding=False, thinking=False, loaded=False),
        ModelInfo("x"),  # in neither: nothing known
    )


async def test_a_model_list_the_server_hasnt_got_fails() -> None:
    with pytest.raises(ModelFailed):
        await listed("generic", {})


async def test_an_extra_list_the_server_hasnt_got_leaves_its_facts_unknown() -> None:
    bare = {"/v1/models": INSTANCE["/v1/models"]}  # no /props
    assert (await listed("llamacpp", bare))[0].vision is None
    ids_only = {"/v1/models": (200, {"data": [{"id": "chat-model"}]})}  # no /api/v1/models
    assert await listed("lmstudio", ids_only) == (ModelInfo("chat-model"),)


async def test_only_entries_with_a_text_id_are_models() -> None:
    odd = {"/v1/models": (200, {"data": [{"id": 7}, {}, "text", {"id": "a"}]})}
    assert await listed("generic", odd) == (ModelInfo("a"),)
    with pytest.raises(ModelFailed) as failed:
        await listed("generic", {"/v1/models": (200, {"data": {"id": "a"}})})
    assert failed.value.reason == "unreadable"


async def embedded(answer: object, texts: tuple[str, ...] = ("one", "two")) -> object:
    sent = list[bytes]()

    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(request.read())
        body = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        return httpx.Response(200, content=body)

    link = Link("http://models.test/v1", transport=httpx.MockTransport(reply))
    adapter = OpenAICompatible(link, PROFILES["vllm"])
    vectors = await adapter.embed("embed-model", texts, deadline=anyio.current_time() + 5)
    assert json.loads(sent[0]) == {"model": "embed-model", "input": list(texts)}
    return vectors


async def test_vectors_are_matched_by_index_and_only_model_and_texts_are_sent() -> None:
    rows = [{"index": 1, "embedding": [0.0, 1.0]}, {"index": 0, "embedding": [1, 0]}]
    assert await embedded({"data": rows, "usage": {"prompt_tokens": 7}}) == (
        [(1.0, 0.0), (0.0, 1.0)],
        7,
    )
    zero = {"prompt_tokens": 0, "total_tokens": 0}  # LM Studio's: the gateway estimates instead
    assert await embedded({"data": rows, "usage": zero}) == ([(1.0, 0.0), (0.0, 1.0)], 0)


@pytest.mark.parametrize(
    "answer",
    [
        {"data": [{"embedding": [1.0]}, {"index": 1, "embedding": [1.0]}]},
        {"data": [{"index": i, "embedding": [1.0]} for i in (0, 0, 1)]},  # 3 rows for 2 texts
        {"data": [{"index": 0, "embedding": [1.0]}]},
        {"data": [{"index": i, "embedding": [1.0]} for i in (0, 2)]},  # no text has index 2
        {"data": [{"index": 0, "embedding": [1.0]}, {"index": 1, "embedding": ["1.0"]}]},
        b'{"data": [{"index": 0, "embedding": [1e999]}, {"index": 1, "embedding": [1]}]}',
        b'{"data": [{"index": 0, "embedding": [1' + b"0" * 400 + b"]}]}",
        b'{"data": [{"index": 0, "embedding": [NaN]}, {"index": 1, "embedding": [1]}]}',
    ],
)
async def test_an_embedding_answer_that_cannot_be_trusted_is_unreadable(answer: object) -> None:
    with pytest.raises(ModelFailed) as failed:
        await embedded(answer)
    assert failed.value.reason == "unreadable"


async def test_an_answer_over_the_size_limit_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("fource.models.streams.MAX_ANSWER_BYTES", 16)
    with pytest.raises(ModelFailed) as failed:
        await embedded({"data": [{"index": i, "embedding": [1.0]} for i in (0, 1)]})
    assert failed.value.reason == "too_large"


async def test_a_501_to_an_embedding_request_means_the_model_gives_none() -> None:
    adapter, _ = server("generic", {"/v1/embeddings": (501, b"Not Implemented")})
    with pytest.raises(ModelUnsupported) as refused:
        await adapter.embed("chat-model", ("one",), deadline=anyio.current_time() + 5)
    assert refused.value.reason == "no_embeddings"
