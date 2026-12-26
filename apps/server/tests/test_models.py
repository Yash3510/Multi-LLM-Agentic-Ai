from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

import httpx
import pytest
from pydantic import SecretStr

from fource.common import Settings
from fource.db import Database
from fource.identity import Role, create_user
from fource.ledger import read_entries
from fource.models import open_gateway
from fource.server.main import create_app

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
ADDRESS = "http://models.test:11434/v1"
KEY = "model-server-key-0123"
NOTHING: dict[str, object] = {"reachable": False, "kind": None, "models": []}
type Answer = Callable[[httpx.Request], httpx.Response]


def serving(seen: list[str]) -> Answer:
    """An Ollama with a chat model loaded, a vision model not loaded and an embedding model."""
    models = [
        {"name": "chat-model:latest", "capabilities": ["completion"]},
        {"name": "vision-model:latest", "capabilities": ["completion", "vision"]},
        {"name": "embed-model:latest", "capabilities": ["embedding"]},
    ]
    loaded = [{"name": "chat-model:latest", "context_length": 4096}]

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        listed = {"/api/tags": models, "/api/ps": loaded}[request.url.path]
        return httpx.Response(200, json={"models": listed})

    return answer


@asynccontextmanager
async def client_for(
    settings: Settings,
    answer: Answer | None = None,
    *,
    roles: tuple[Role, ...] = (Role.VIEWER,),
    kind: str = "ollama",
) -> AsyncGenerator[tuple[httpx.AsyncClient, Database]]:
    """The app with ada@example.com, not signed in yet, and its database. With `answer`, a
    model server is configured and `answer` plays it; without, none is."""
    gateway = None
    if answer is not None:
        served = settings.model_copy(
            update={
                "model_server_url": ADDRESS,
                "model_server_api_key": SecretStr(KEY),
                "model_server_kind": kind,
            }
        )
        gateway = open_gateway(served, transport=httpx.MockTransport(answer))
    app = create_app(settings, models=gateway)
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        await create_user(session, email="ada@example.com", password=PASSWORD, roles=list(roles))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, database
    if gateway is not None:
        await gateway.close()
    await database.dispose()


async def sign_in(client: httpx.AsyncClient) -> None:
    body = {"email": "ada@example.com", "password": PASSWORD}
    assert (await client.post("/api/auth/signin", json=body)).status_code == 200


async def entry_count(database: Database, settings: Settings) -> int:
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        return len([entry async for entry in read_entries(session)])


async def test_without_a_model_server_the_list_is_empty_and_unreachable(
    settings: Settings,
) -> None:
    async with client_for(settings) as (client, _):
        await sign_in(client)
        response = await client.get("/api/models")
    assert (response.status_code, response.json()) == (200, NOTHING)


async def test_the_chat_models_are_listed_and_the_embedding_one_is_not(
    settings: Settings,
) -> None:
    async with client_for(settings, serving([])) as (client, _):
        await sign_in(client)
        response = await client.get("/api/models")
    assert response.status_code == 200
    assert response.json() == {
        "reachable": True,
        "kind": "ollama",
        "models": [
            {"id": "chat-model:latest", "context_length": 4096},
            {"id": "vision-model:latest", "context_length": None},  # not loaded: no context yet
        ],
    }
    assert "models.test" not in response.text and "11434" not in response.text
    assert KEY not in response.text


def serving_vllm(request: httpx.Request) -> httpx.Response:
    """A vLLM with a chat model and an embedding model, which its list doesn't tell apart."""
    models = [
        {"id": "chat-model", "max_model_len": 8192},
        {"id": "embed-model", "max_model_len": 512},
    ]
    return httpx.Response(200, json={"data": models})


async def test_a_model_the_server_does_not_mark_stays_listed(settings: Settings) -> None:
    async with client_for(settings, serving_vllm, kind="vllm") as (client, _):
        await sign_in(client)
        response = await client.get("/api/models")
    assert response.json()["models"] == [
        {"id": "chat-model", "context_length": 8192},
        {"id": "embed-model", "context_length": 512},
    ]


async def test_asking_again_reads_the_held_list_and_writes_no_entry(settings: Settings) -> None:
    seen = list[str]()
    async with client_for(settings, serving(seen)) as (client, database):
        await sign_in(client)
        before = await entry_count(database, settings)
        first, second = await client.get("/api/models"), await client.get("/api/models")
        assert await entry_count(database, settings) == before
    assert first.json() == second.json()
    assert seen == ["/api/tags", "/api/ps"]  # one list, read once


def refused_connection(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(f"nothing listens at {request.url}")


def refused_key(request: httpx.Request) -> httpx.Response:
    return httpx.Response(401, json={"error": f"{KEY} is not the key"})


def failing(request: httpx.Request) -> httpx.Response:
    return httpx.Response(500, text=f"{request.url} broke")


def not_a_list(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, text=f"<html>{request.url}</html>")


@pytest.mark.parametrize("answer", [refused_connection, refused_key, failing, not_a_list])
async def test_a_model_server_that_cannot_be_used_gives_no_reason_away(
    settings: Settings, answer: Answer
) -> None:
    async with client_for(settings, answer) as (client, _):
        await sign_in(client)
        response = await client.get("/api/models")
    # The whole body: neither the address, the key nor the server's words have a place in it.
    assert (response.status_code, response.json()) == (200, NOTHING)


async def test_the_contract_declares_the_refusals_in_the_error_envelope(
    settings: Settings,
) -> None:
    responses = create_app(settings).openapi()["paths"]["/api/models"]["get"]["responses"]
    for status in ("401", "403", "503"):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema["$ref"] == "#/components/schemas/ErrorOut"


async def test_signed_out_or_waiting_is_refused_before_the_model_server_is_asked(
    settings: Settings,
) -> None:
    seen = list[str]()
    async with client_for(settings, serving(seen), roles=()) as (client, _):
        signed_out = await client.get("/api/models")
        await sign_in(client)
        waiting = await client.get("/api/models")
    assert (signed_out.status_code, signed_out.json()["error"]["code"]) == (
        401,
        "not_authenticated",
    )
    assert (waiting.status_code, waiting.json()["error"]["code"]) == (403, "approval_pending")
    assert seen == []
