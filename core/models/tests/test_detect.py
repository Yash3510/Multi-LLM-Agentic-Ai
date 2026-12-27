from collections.abc import Mapping

import anyio
import httpx
import pytest

from fource.models import ModelUnavailable, ServerKind
from fource.models.link import Link
from fource.models.profiles import detect

pytestmark = pytest.mark.anyio
BASE = "http://models.test:8080/v1"
KEY = "model-key-value"
type Route = tuple[int, object]  # a status and a JSON body (bytes are sent as they are)
# The list shapes each server sends, as recorded in the facts; model ids are neutral.
LLAMA_ITEM = {
    "id": "chat-model",
    "object": "model",
    "owned_by": "llamacpp",
    "meta": {"n_ctx": 14848},
}
LLAMACPP: dict[str, Route] = {"/v1/models": (200, {"models": [{}], "data": [LLAMA_ITEM]})}
LLAMACPP_ROUTER: dict[str, Route] = {
    "/v1/models": (
        200,
        {
            "object": "list",
            "data": [
                {**LLAMA_ITEM, "status": {"value": "loaded"}, "context_length": 40960},
                {"id": "embed-model", "owned_by": "llamacpp", "status": {"value": "unloaded"}},
            ],
        },
    )
}
OLLAMA_ROUTES: dict[str, Route] = {
    "/api/version": (200, {"version": "0.40.15"}),
    "/": (200, b"Ollama is running"),
}
OLLAMA: dict[str, Route] = {
    "/v1/models": (200, {"data": [{"id": "chat-model:latest", "owned_by": "library"}]}),
    **OLLAMA_ROUTES,
}
OLLAMA_NOTHING_PULLED: dict[str, Route] = {
    "/v1/models": (200, {"object": "list", "data": None}),
    **OLLAMA_ROUTES,
}
VLLM: dict[str, Route] = {
    "/v1/models": (
        200,
        {"data": [{"id": "chat-model", "owned_by": "vllm", "max_model_len": 4096}]},
    ),
    "/version": (200, {"version": "0.33.0"}),
}
LMSTUDIO_LIST: Route = (
    200,
    {"models": [{"type": "llm", "key": "chat-model", "loaded_instances": [{"id": "chat-model"}]}]},
)
LMSTUDIO: dict[str, Route] = {
    "/v1/models": (200, {"data": [{"id": "chat-model", "owned_by": "organization_owner"}]}),
    "/api/version": (200, {"error": "Unexpected endpoint or method. (GET /api/version)"}),
    "/api/v1/models": LMSTUDIO_LIST,
}
LMSTUDIO_NOTHING_LOADED: dict[str, Route] = {**LMSTUDIO, "/v1/models": (200, {"data": []})}
GENERIC: dict[str, Route] = {"/v1/models": (200, {"data": [{"id": "chat-model"}]})}
# One signal of a kind without the other: a server with a version route and a home page, and
# one that names llama.cpp as owner without either of its list shapes.
ONE_SIGNAL: dict[str, Route] = {
    **GENERIC,
    "/api/version": (200, {"version": "1.0"}),
    "/": (200, b"Welcome"),
}
OWNER_ONLY: dict[str, Route] = {"/v1/models": (200, {"data": [{**LLAMA_ITEM, "meta": None}]})}
VLLM_LIST_ONLY: dict[str, Route] = {"/v1/models": VLLM["/v1/models"]}
# An owner that is not a word: no signal, and no internal error.
OWNER_LIST: dict[str, Route] = {"/v1/models": (200, {"data": [{"owned_by": ["llamacpp"]}]})}
OWNER_OBJECT: dict[str, Route] = {"/v1/models": (200, {"data": [{"owned_by": {"o": 1}}]})}
# A kind's field on the first item of its list and not on the second.
ROUTER_ONE_STATUS: dict[str, Route] = {
    "/v1/models": (
        200,
        {"data": [{**LLAMA_ITEM, "status": {"value": "loaded"}}, {"owned_by": "llamacpp"}]},
    )
}
VLLM_ONE_LENGTH: dict[str, Route] = {
    **VLLM,
    "/v1/models": (
        200,
        {"data": [{"owned_by": "vllm", "max_model_len": 4096}, {"owned_by": "vllm"}]},
    ),
}
LMSTUDIO_ONE_LOADABLE: dict[str, Route] = {
    **LMSTUDIO,
    "/api/v1/models": (
        200,
        {"models": [{"key": "chat-model", "loaded_instances": []}, {"key": "other-model"}]},
    ),
}


def fake(routes: Mapping[str, Route | list[Route]]) -> tuple[Link, list[httpx.Request]]:
    """A server answering GETs from `routes` (a list is answered in turn) and 404 elsewhere;
    any other method fails the test, since detection only reads."""
    seen = list[httpx.Request]()

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.method == "GET"
        route = routes.get(request.url.path, (404, b"404 page not found"))
        status, body = route.pop(0) if isinstance(route, list) else route
        if isinstance(body, bytes):
            return httpx.Response(status, content=body)
        return httpx.Response(status, json=body)

    return Link(BASE, api_key=KEY, transport=httpx.MockTransport(answer), pause=0.01), seen


async def detected(routes: Mapping[str, Route | list[Route]]) -> tuple[ServerKind, bool]:
    link, _ = fake(routes)
    return await detect(link, deadline=anyio.current_time() + 5)


@pytest.mark.parametrize(
    ("routes", "kind"),
    [
        (LLAMACPP, "llamacpp"),
        (LLAMACPP_ROUTER, "llamacpp"),
        (OLLAMA, "ollama"),
        (VLLM, "vllm"),
        (LMSTUDIO, "lmstudio"),
        (GENERIC, "generic"),
        (ONE_SIGNAL, "generic"),
        (OWNER_ONLY, "generic"),
        (VLLM_LIST_ONLY, "generic"),
        (OWNER_LIST, "generic"),
        (OWNER_OBJECT, "generic"),
        (ROUTER_ONE_STATUS, "generic"),
        (VLLM_ONE_LENGTH, "generic"),
        (LMSTUDIO_ONE_LOADABLE, "generic"),
    ],
)
async def test_each_server_is_found_from_gets_with_the_key(
    routes: dict[str, Route], kind: str
) -> None:
    link, seen = fake(routes)
    assert await detect(link, deadline=anyio.current_time() + 5) == (kind, True)
    for request in seen:
        assert request.headers["authorization"] == f"Bearer {KEY}"
        assert request.url.host == "models.test"


async def test_an_empty_list_is_never_taken_for_llama_cpp() -> None:
    assert await detected(OLLAMA_NOTHING_PULLED) == ("ollama", True)
    assert await detected(LMSTUDIO_NOTHING_LOADED) == ("lmstudio", True)
    # Nothing to go on: generic, but not kept, so the next call asks again.
    assert await detected({"/v1/models": (200, {"data": []})}) == ("generic", False)


async def test_a_redirect_is_never_followed() -> None:
    hosts = list[str]()

    def moved(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        if request.url.host == "elsewhere.test":  # what following it would find
            return httpx.Response(200, json=LLAMACPP["/v1/models"][1])
        if request.url.path == "/v1/models":
            return httpx.Response(302, headers={"Location": "http://elsewhere.test/v1/models"})
        return httpx.Response(404)

    link = Link(BASE, api_key=KEY, transport=httpx.MockTransport(moved))
    assert await detect(link, deadline=anyio.current_time() + 5) == ("generic", False)
    assert set(hosts) == {"models.test"}


@pytest.mark.parametrize(
    ("route", "reason"),
    [((401, b""), "auth"), ((403, b""), "auth"), ((502, b"Bad Gateway"), "unavailable")],
)
async def test_a_refused_key_or_a_server_error_ends_detection(route: Route, reason: str) -> None:
    with pytest.raises(ModelUnavailable) as refused:
        await detected({"/v1/models": route})
    assert refused.value.reason == reason


async def test_no_server_ends_detection() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    link = Link(BASE, transport=httpx.MockTransport(refuse))
    with pytest.raises(ModelUnavailable) as refused:
        await detect(link, deadline=anyio.current_time() + 5)
    assert refused.value.reason == "unreachable"


async def test_llama_cpp_loading_its_model_is_waited_out() -> None:
    loading: Route = (503, {"error": {"message": "Loading model", "type": "unavailable_error"}})
    listed = LLAMACPP["/v1/models"]
    link, seen = fake({"/v1/models": [loading, loading, listed]})
    assert await detect(link, deadline=anyio.current_time() + 5) == ("llamacpp", True)
    assert len(seen) == 3
