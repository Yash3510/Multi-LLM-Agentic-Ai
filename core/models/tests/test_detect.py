from collections.abc import Mapping

import anyio
import httpx
import pytest

from fource.models import ServerKind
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
