import hashlib
import uuid
from collections.abc import AsyncIterator

import anyio
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select, update

from fource.common import Settings, now
from fource.db import Database, Org
from fource.identity import Role, User, create_user
from fource.jobs import Job, JobState
from fource.knowledge import Classification, Document, create_collection
from fource.ledger import Entry, read_entries
from fource.server.main import create_app
from fource.server.migrate import downgrade

pytestmark = pytest.mark.anyio
PASSWORD = "correct horse battery"
COLLECTIONS = "/api/collections"
DATA = b"Line 3 stopped at 04:10 for a jam.\n"


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    """Zoe, an Admin; Ada and Cy, Viewers; Bo, with no role. The in-process transport sends no
    lifespan events, so the engine is closed here."""
    app = create_app(settings)
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    roles = {"Zoe": [Role.ADMIN], "Ada": [Role.VIEWER], "Cy": [Role.VIEWER], "Bo": []}
    async with database.org_session(org_id) as session:
        for name, held in roles.items():
            email = f"{name.lower()}@example.com"
            await create_user(
                session, email=email, password=PASSWORD, roles=held, display_name=name
            )
    yield app
    await database.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def sign_in(client: httpx.AsyncClient, name: str) -> None:
    client.cookies.clear()
    body = {"email": f"{name}@example.com", "password": PASSWORD}
    assert (await client.post("/api/auth/signin", json=body)).status_code == 200


async def create(client: httpx.AsyncClient, name: str, **fields: str) -> httpx.Response:
    headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    return await client.post(COLLECTIONS, json={"name": name, **fields}, headers=headers)


async def recorded(app: FastAPI, settings: Settings) -> list[Entry]:
    """The knowledge entries of the ledger."""
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        entries = [entry async for entry in read_entries(session)]
    return [entry for entry in entries if entry.type.startswith("knowledge.")]


async def user_id(app: FastAPI, settings: Settings, name: str) -> uuid.UUID:
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        found = await session.scalar(select(User.id).where(User.email == f"{name}@example.com"))
    assert found is not None
    return found


def refusal(response: httpx.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


async def upload(
    client: httpx.AsyncClient,
    collection: object,
    name: str | None,
    content: bytes | AsyncIterator[bytes] = DATA,
    **headers: str,
) -> httpx.Response:
    return await client.post(
        f"{COLLECTIONS}/{collection}/documents",
        params={} if name is None else {"name": name},
        content=content,
        headers={"X-CSRF-Token": client.cookies["fource_csrf"], **headers},
    )


async def act(
    client: httpx.AsyncClient, verb: str, collection: object, document: object
) -> httpx.Response:
    """Retries or removes a document, as the web app would."""
    url = f"{COLLECTIONS}/{collection}/documents/{document}"
    headers = {"X-CSRF-Token": client.cookies["fource_csrf"]}
    if verb == "retry":
        return await client.post(f"{url}/retry", headers=headers)
    return await client.delete(url, headers=headers)


async def leave(app: FastAPI, settings: Settings, **columns: str) -> None:
    """Puts every document where reading it could have left it."""
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        await session.execute(update(Document).values(**columns))


async def adas_collection(client: httpx.AsyncClient) -> str:
    """A collection Ada owns; she stays signed in."""
    await sign_in(client, "ada")
    return (await create(client, "Handbooks")).json()["id"]


async def test_a_viewer_creates_a_collection_and_owns_it(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "ada")
    response = await create(client, " Handbooks ")
    assert response.status_code == 201
    created = response.json()
    ada = await user_id(app, settings, "ada")
    assert created == {
        "id": created["id"],
        "name": "Handbooks",
        "description": "",
        "classification": "INTERNAL",
        "owner": {"id": str(ada), "name": "Ada"},
        "documents": 0,
        "ingesting": 0,
        "last_parsed_at": None,
    }
    [entry] = await recorded(app, settings)
    assert (entry.type, entry.actor) == ("knowledge.collection.create", f"user:{ada}")


async def test_the_list_says_every_approved_account_may_create(
    client: httpx.AsyncClient,
) -> None:
    await sign_in(client, "zoe")
    made = await create(client, "Standards", description="Ours.", classification="RESTRICTED")
    await sign_in(client, "ada")
    listed = (await client.get(COLLECTIONS)).json()
    assert listed == {"collections": [made.json()], "may_create": True}


async def test_a_waiting_account_is_refused_and_a_signed_out_one_too(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    one = f"{COLLECTIONS}/{uuid.uuid4()}"
    for path in (COLLECTIONS, one):
        assert refusal(await client.get(path)) == (401, "not_authenticated")
    await sign_in(client, "bo")
    for path in (COLLECTIONS, one):
        assert refusal(await client.get(path)) == (403, "approval_pending")
    assert refusal(await create(client, "Handbooks")) == (403, "approval_pending")
    assert await recorded(app, settings) == []


async def test_a_taken_name_is_409_and_nothing_more_is_recorded(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "ada")
    assert (await create(client, "Handbooks")).status_code == 201
    assert refusal(await create(client, "Handbooks")) == (409, "collection_name_taken")
    assert len(await recorded(app, settings)) == 1


@pytest.mark.parametrize(
    "fields",
    [
        {"name": "   "},
        {"name": "x" * 101},
        {"name": "Handbooks", "description": "x" * 1001},
        {"name": "Handbooks", "classification": "SECRET"},
    ],
)
async def test_an_unusable_collection_is_422(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, fields: dict[str, str]
) -> None:
    await sign_in(client, "ada")
    response = await create(client, **fields)
    assert refusal(response) == (422, "validation_failed")
    assert await recorded(app, settings) == []


async def test_creating_needs_the_csrf_header(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "ada")
    response = await client.post(COLLECTIONS, json={"name": "Handbooks"})
    assert refusal(response) == (403, "csrf_failed")
    assert await recorded(app, settings) == []


async def test_the_view_says_who_may_upload(settings: Settings, client: httpx.AsyncClient) -> None:
    await sign_in(client, "ada")
    made = (await create(client, "Handbooks")).json()
    may_upload = {}
    for name in ("ada", "zoe", "cy"):
        await sign_in(client, name)
        view = (await client.get(f"{COLLECTIONS}/{made['id']}")).json()
        may_upload[name] = view.pop("may_upload")
        cap = settings.knowledge_max_file_mb * 1024 * 1024
        kinds = [".txt", ".md", ".csv", ".pdf", ".docx", ".xlsx", ".pptx"]
        assert view == {
            "collection": made,
            "documents": [],
            "limits": {"kinds": kinds, "max_bytes": cap},
        }
    assert may_upload == {"ada": True, "zoe": True, "cy": False}


async def test_an_unknown_or_foreign_collection_is_404(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    database: Database = app.state.database
    async with database.session() as session:
        other = Org(slug="other", name="Other")
        session.add(other)
        await session.commit()
    async with database.org_session(other.id) as session:
        eve = await create_user(
            session, email="eve@example.com", password=PASSWORD, roles=[Role.ADMIN]
        )
    async with database.org_session(other.id) as session:
        theirs = await create_collection(
            session,
            name="Theirs",
            description="",
            classification=Classification.INTERNAL,
            owner=eve.id,
        )
    await sign_in(client, "zoe")
    for unknown in (uuid.uuid4(), theirs.id):
        response = await client.get(f"{COLLECTIONS}/{unknown}")
        assert refusal(response) == (404, "collection_not_found")
    response = await client.get(f"{COLLECTIONS}/not-an-id")
    assert refusal(response) == (422, "validation_failed")
    assert (await client.get(COLLECTIONS)).json()["collections"] == []


async def test_the_contract_declares_the_error_envelope_for_the_knowledge_routes(
    app: FastAPI,
) -> None:
    paths = app.openapi()["paths"]
    declared = {
        (COLLECTIONS, "get"): ["401", "403", "503"],
        (COLLECTIONS, "post"): ["401", "403", "409", "422", "503"],
        (COLLECTIONS + "/{collection_id}", "get"): ["401", "403", "404", "422", "503"],
        (COLLECTIONS + "/{collection_id}/documents", "post"): [
            *["401", "403", "404", "413", "415", "422", "503"]
        ],
        (COLLECTIONS + "/{collection_id}/documents/{document_id}/retry", "post"): [
            *["401", "403", "404", "409", "422", "503"]
        ],
        (COLLECTIONS + "/{collection_id}/documents/{document_id}", "delete"): [
            *["401", "403", "404", "422", "503"]
        ],
    }
    for (path, method), statuses in declared.items():
        for status in statuses:
            content = paths[path][method]["responses"][status]["content"]
            assert content["application/json"]["schema"]["$ref"].endswith("/ErrorOut")


async def test_before_the_knowledge_tables_exist_the_routes_say_so(
    settings: Settings, client: httpx.AsyncClient
) -> None:
    await sign_in(client, "ada")
    url = settings.database_url.get_secret_value()
    await anyio.to_thread.run_sync(downgrade, url, "0010")
    one = f"{COLLECTIONS}/{uuid.uuid4()}"
    for path in (COLLECTIONS, one):
        assert refusal(await client.get(path)) == (503, "setup_incomplete")
    assert refusal(await create(client, "Handbooks")) == (503, "setup_incomplete")
    assert refusal(await upload(client, uuid.uuid4(), "notes.txt")) == (503, "setup_incomplete")
    for verb in ("retry", "remove"):
        response = await act(client, verb, uuid.uuid4(), uuid.uuid4())
        assert refusal(response) == (503, "setup_incomplete")


async def test_an_upload_is_stored_and_listed_newest_first(client: httpx.AsyncClient) -> None:
    one = await adas_collection(client)
    first = await upload(client, one, "notes.txt")
    assert first.status_code == 201
    document = first.json()["document"]
    assert first.json() == {
        "document": {
            "id": document["id"],
            "name": "notes.txt",
            "kind": "txt",
            "size": len(DATA),
            "sha256": hashlib.sha256(DATA).hexdigest(),
            "state": "scanning",
            "reason_code": None,
            "reason": None,
            "scan": None,
            "ocr_pages": None,
            "added_at": document["added_at"],
            "added_by": "Ada",
        },
        "duplicate": False,
    }
    again = await upload(client, one, "copy.md")
    assert (again.status_code, again.json()) == (200, {"document": document, "duplicate": True})
    second = (await upload(client, one, "plan.md", b"# Plan\n")).json()["document"]
    view = (await client.get(f"{COLLECTIONS}/{one}")).json()
    assert view["documents"] == [second, document]
    assert view["collection"]["ingesting"] == 2


async def test_a_document_whose_job_failed_for_good_is_answered_as_failed(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    one = await adas_collection(client)
    await upload(client, one, "notes.txt")
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:
        # The attempts ran out: the document's row still says it is being scanned.
        await session.execute(update(Job).values(state=JobState.FAILED, finished_at=now()))
    view = (await client.get(f"{COLLECTIONS}/{one}")).json()
    [document] = view["documents"]
    assert (document["state"], document["reason_code"]) == ("failed", "retries_exhausted")
    assert document["reason"]
    assert view["collection"]["ingesting"] == 0


async def test_only_the_owner_or_an_admin_uploads(client: httpx.AsyncClient) -> None:
    one = await adas_collection(client)
    await sign_in(client, "cy")
    assert refusal(await upload(client, one, "notes.txt")) == (403, "not_collection_owner")
    unknown = await upload(client, uuid.uuid4(), "notes.txt")
    assert refusal(unknown) == (404, "collection_not_found")
    await sign_in(client, "zoe")
    without = await client.post(f"{COLLECTIONS}/{one}/documents?name=notes.txt", content=DATA)
    assert refusal(without) == (403, "csrf_failed")
    assert (await upload(client, one, "notes.txt")).status_code == 201


@pytest.mark.parametrize(
    ("name", "content", "status", "code"),
    [
        ("tool.exe", DATA, 415, "unsupported_file_type"),
        ("notes.txt", b"not\x00text", 415, "unsupported_file_type"),
        ("", DATA, 422, "invalid_file_name"),
        (None, DATA, 422, "validation_failed"),
    ],
)
async def test_an_unusable_file_is_refused(
    app: FastAPI,
    settings: Settings,
    client: httpx.AsyncClient,
    name: str | None,
    content: bytes,
    status: int,
    code: str,
) -> None:
    one = await adas_collection(client)
    assert refusal(await upload(client, one, name, content)) == (status, code)
    assert [entry.type for entry in await recorded(app, settings)] == [
        "knowledge.collection.create"
    ]


@pytest.mark.parametrize("declares_its_length", [True, False])
async def test_a_file_over_the_cap_is_413(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, declares_its_length: bool
) -> None:
    app.state.settings = settings.model_copy(update={"knowledge_max_file_mb": 1})
    one = await adas_collection(client)
    chunk, chunks, pulled = b"x" * 65_536, 17, 0  # just over 1 MiB

    async def body() -> AsyncIterator[bytes]:
        nonlocal pulled
        for _ in range(chunks):
            pulled += 1
            yield chunk

    headers = {"Content-Length": str(chunks * len(chunk))} if declares_its_length else {}
    response = await upload(client, one, "notes.txt", body(), **headers)
    assert refusal(response) == (413, "file_too_large")
    assert "FOURCE_KNOWLEDGE_MAX_FILE_MB" in response.json()["error"]["message"]
    # A length that says it is too large is believed before any byte is read.
    assert (pulled == 0) is declares_its_length
    assert (await client.get(f"{COLLECTIONS}/{one}")).json()["documents"] == []


async def test_a_long_file_is_stored_whole(client: httpx.AsyncClient) -> None:
    """Its first 64 KiB end half way through a character, which is no reason to refuse it."""
    one = await adas_collection(client)
    content = b"x" * 65_535 + "\u00e9".encode() * 40_000

    async def body() -> AsyncIterator[bytes]:
        for start in range(0, len(content), 10_000):
            yield content[start : start + 10_000]

    document = (await upload(client, one, "long.txt", body())).json()["document"]
    assert (document["size"], document["sha256"]) == (
        len(content),
        hashlib.sha256(content).hexdigest(),
    )


async def test_a_failed_document_is_retried_and_then_removed(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    one = await adas_collection(client)
    document = (await upload(client, one, "notes.txt")).json()["document"]["id"]
    database: Database = app.state.database
    org_id = await database.org_id(settings.org)
    assert org_id is not None
    async with database.org_session(org_id) as session:  # its attempts ran out
        await session.execute(update(Job).values(state=JobState.FAILED, finished_at=now()))

    await sign_in(client, "zoe")  # an Admin, who doesn't own the collection
    retried = await act(client, "retry", one, document)
    assert (retried.status_code, retried.content) == (202, b"")
    [shown] = (await client.get(f"{COLLECTIONS}/{one}")).json()["documents"]
    assert (shown["state"], shown["reason_code"]) == ("scanning", None)

    await sign_in(client, "ada")
    removed = await act(client, "remove", one, document)
    assert (removed.status_code, removed.content) == (204, b"")
    assert (await client.get(f"{COLLECTIONS}/{one}")).json()["documents"] == []
    last = [(entry.type, entry.actor) for entry in await recorded(app, settings)][-2:]
    zoe, ada = await user_id(app, settings, "zoe"), await user_id(app, settings, "ada")
    assert last == [
        ("knowledge.document.retry", f"user:{zoe}"),
        ("knowledge.document.remove", f"user:{ada}"),
    ]


@pytest.mark.parametrize("verb", ["retry", "remove"])
async def test_only_the_owner_or_an_admin_retries_or_removes(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, verb: str
) -> None:
    one = await adas_collection(client)
    document = (await upload(client, one, "notes.txt")).json()["document"]["id"]
    await leave(app, settings, state="failed", reason_code="unreadable")
    method, tail = ("POST", "/retry") if verb == "retry" else ("DELETE", "")
    without = await client.request(method, f"{COLLECTIONS}/{one}/documents/{document}{tail}")
    assert refusal(without) == (403, "csrf_failed")
    await sign_in(client, "cy")
    assert refusal(await act(client, verb, one, document)) == (403, "not_collection_owner")
    assert len(await recorded(app, settings)) == 2  # the collection and the upload


@pytest.mark.parametrize("verb", ["retry", "remove"])
async def test_a_document_is_found_only_in_its_own_collection(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, verb: str
) -> None:
    one = await adas_collection(client)
    document = (await upload(client, one, "notes.txt")).json()["document"]["id"]
    await leave(app, settings, state="failed", reason_code="unreadable")
    other = (await create(client, "Standards")).json()["id"]
    for collection, sought in ((other, document), (one, uuid.uuid4())):
        response = await act(client, verb, collection, sought)
        assert refusal(response) == (404, "document_not_found")
    response = await act(client, verb, uuid.uuid4(), document)
    assert refusal(response) == (404, "collection_not_found")
    [shown] = (await client.get(f"{COLLECTIONS}/{one}")).json()["documents"]
    assert shown["state"] == "failed"


@pytest.mark.parametrize("code", ["document_not_failed", "document_refused", "duplicate_document"])
async def test_what_cannot_be_retried_is_409(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient, code: str
) -> None:
    one = await adas_collection(client)
    document = (await upload(client, one, "notes.txt")).json()["document"]["id"]
    if code == "document_refused":
        await leave(app, settings, state="failed", reason_code="refused")
    if code == "duplicate_document":  # a failed document doesn't count: it goes in again
        await leave(app, settings, state="failed", reason_code="unreadable")
        assert (await upload(client, one, "notes.txt")).status_code == 201
    assert refusal(await act(client, "retry", one, document)) == (409, code)
