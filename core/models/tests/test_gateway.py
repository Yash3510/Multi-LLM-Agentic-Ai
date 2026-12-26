import os
import time
from collections.abc import Mapping
from pathlib import Path

import anyio
import httpx
import pytest

from fource.common import Settings
from fource.models import (
    Gateway,
    ModelInfo,
    ModelTimeout,
    ModelUnavailable,
    ModelUnsupported,
    open_gateway,
)
from fource.models.link import Link

pytestmark = pytest.mark.anyio
BASE = "http://models.test:8080/v1"
type Route = tuple[int, object]
LLAMACPP: dict[str, Route] = {
    "/v1/models": (200, {"models": [{}], "data": [{"id": "chat-model", "owned_by": "llamacpp"}]}),
    "/props": (200, {"modalities": {"vision": False}}),
}
LOADING: Route = (503, {"error": {"message": "Loading model", "type": "unavailable_error"}})
EMPTY: Route = (200, {"data": []})


def serving(routes: Mapping[str, Route], seen: list[str] | None = None) -> Link:
    """A link to a server answering GETs from `routes` (404 elsewhere), noting each path."""

    def answer(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request.url.path)
        status, body = routes.get(request.url.path, (404, b"File Not Found"))
        if isinstance(body, bytes):
            return httpx.Response(status, content=body)
        return httpx.Response(status, json=body)

    return Link(BASE, transport=httpx.MockTransport(answer), pause=0.01)


async def test_without_a_server_the_gateway_is_off() -> None:
    gateway = Gateway(None)
    assert (gateway.configured, gateway.kind) == (False, None)
    with pytest.raises(ModelUnavailable) as off:
        await gateway.models()
    assert off.value.reason == "off"
    await gateway.close()


async def test_a_set_kind_is_used_without_probing() -> None:
    seen = list[str]()
    gateway = Gateway(serving(LLAMACPP, seen), kind="vllm")
    assert gateway.kind == "vllm"
    assert await gateway.models() == (ModelInfo("chat-model", loaded=True),)
    assert seen == ["/v1/models"]


async def test_a_found_kind_is_kept_for_the_life_of_the_gateway() -> None:
    seen = list[str]()
    gateway = Gateway(serving(LLAMACPP, seen))
    assert gateway.kind is None
    expected = (ModelInfo("chat-model", vision=False, loaded=True),)
    assert await gateway.models() == expected
    assert await gateway.models() == expected
    assert gateway.kind == "llamacpp"
    # Found once: one probe of the list, then two lists, each with the instance's /props.
    assert seen == ["/v1/models"] + ["/v1/models", "/props"] * 2


async def test_a_cached_list_is_not_fetched_again_and_a_plain_call_still_is() -> None:
    seen = list[str]()
    gateway = Gateway(serving(LLAMACPP, seen), kind="vllm")
    first = await gateway.models(cached=True)  # nothing held yet, so this one fetches
    assert await gateway.models(cached=True) == first
    assert seen == ["/v1/models"]
    await gateway.models()
    assert seen == ["/v1/models"] * 2


async def test_a_failed_search_keeps_nothing_and_the_next_call_searches_again() -> None:
    routes: dict[str, Route] = {"/v1/models": (401, {"error": {"message": "Invalid API Key"}})}
    gateway = Gateway(serving(routes))
    with pytest.raises(ModelUnavailable) as refused:
        await gateway.models()
    assert (refused.value.reason, gateway.kind) == ("auth", None)
    routes.update(LLAMACPP)  # the key was fixed
    assert len(await gateway.models()) == 1
    assert gateway.kind == "llamacpp"


async def test_generic_found_on_an_empty_list_is_not_kept() -> None:
    gateway = Gateway(serving({"/v1/models": EMPTY}))
    assert await gateway.models() == ()
    assert gateway.kind is None


async def test_a_model_named_by_its_file_path_is_refused() -> None:
    path = {
        "/v1/models": (
            200,
            {"models": [], "data": [{"id": "/models/chat-model.gguf", "owned_by": "llamacpp"}]},
        )
    }
    with pytest.raises(ModelUnsupported) as refused:
        await Gateway(serving(path)).models()
    assert refused.value.reason == "unnamed"


async def test_calls_that_start_together_search_for_the_kind_once() -> None:
    seen = list[str]()

    async def slowly(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        await anyio.sleep(0.05)
        status, body = LLAMACPP[request.url.path]
        return httpx.Response(status, json=body)

    gateway = Gateway(Link(BASE, transport=httpx.MockTransport(slowly)))
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(gateway.models)
        tasks.start_soon(gateway.models)
    assert seen.count("/v1/models") == 3  # one probe, then each call's own list


async def never_answers(request: httpx.Request) -> httpx.Response:
    await anyio.sleep(30)
    return httpx.Response(200, json={"data": []})


async def test_the_list_is_given_up_at_the_time_limit() -> None:
    link = Link(BASE, transport=httpx.MockTransport(never_answers))
    with pytest.raises(ModelTimeout):
        await Gateway(link, kind="vllm", timeout=0.2).models()


def configure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **model: str) -> None:
    monkeypatch.chdir(tmp_path)  # no stray .env, and nothing from the developer's shell
    for name in [n for n in os.environ if n.upper().startswith("FOURCE_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("FOURCE_SECRET_KEY", "x" * 40)
    for name, value in model.items():
        monkeypatch.setenv(f"FOURCE_MODEL_{name}", value)


async def test_open_gateway_is_off_without_a_url_and_follows_the_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    configure(monkeypatch, tmp_path)
    off = open_gateway(Settings())
    assert (off.configured, off.kind) == (False, None)
    configure(
        monkeypatch,
        tmp_path,
        SERVER_URL=BASE,
        SERVER_KIND="ollama",
        SERVER_API_KEY="key-from-settings",
    )
    seen = list[httpx.Request]()

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"models": []})

    gateway = open_gateway(Settings(), transport=httpx.MockTransport(answer))
    assert (gateway.configured, gateway.kind) == (True, "ollama")
    assert await gateway.models() == ()  # Ollama's own lists, with the key
    assert [request.url.path for request in seen] == ["/api/tags", "/api/ps"]
    assert {request.headers["authorization"] for request in seen} == {"Bearer key-from-settings"}
    await gateway.close()


async def test_open_gateway_takes_its_time_limit_from_the_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    configure(monkeypatch, tmp_path, SERVER_URL=BASE, TIMEOUT_SECONDS="1")
    gateway = open_gateway(Settings(), transport=httpx.MockTransport(never_answers))
    with anyio.fail_after(10), pytest.raises(ModelTimeout):
        await gateway.models()


@pytest.mark.parametrize(
    ("route", "up"),
    [
        (EMPTY, True),
        ((200, b"<html>not a model list</html>"), False),
        (LOADING, False),  # health never waits for a load
        ((401, b""), False),
    ],
)
async def test_ping_is_one_get_of_the_model_list(route: Route, up: bool) -> None:
    seen = list[str]()
    gateway = Gateway(serving({"/v1/models": route}, seen))  # the kind is still unknown
    assert await gateway.ping() is up
    assert seen == ["/v1/models"]  # never a search for the kind


async def test_ping_asks_ollama_for_its_own_list() -> None:
    seen = list[str]()
    gateway = Gateway(serving({"/api/tags": (200, {"models": []})}, seen), kind="ollama")
    assert await gateway.ping()
    assert seen == ["/api/tags"]


async def test_ping_gives_up_on_a_server_that_never_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("fource.models.gateway.PING_SECONDS", 0.2)
    gateway = Gateway(Link(BASE, transport=httpx.MockTransport(never_answers)))
    started = time.monotonic()
    assert not await gateway.ping()
    assert time.monotonic() - started < 1  # PING_SECONDS is the limit that applied


async def test_ping_without_a_server_says_no() -> None:
    assert not await Gateway(None).ping()
