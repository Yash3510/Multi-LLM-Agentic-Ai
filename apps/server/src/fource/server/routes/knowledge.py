"""Collections of documents: every approved account reads them and may create one (ADR-0049)."""

import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import AfterValidator, BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from fource.knowledge import (
    KINDS,
    SNIFF_BYTES,
    Classification,
    CollectionSummary,
    DocumentState,
    DocumentSummary,
    NotCollectionOwner,
    ReasonCode,
    ScanResult,
    UnsupportedFileType,
    add_document,
    collection_description,
    collection_name,
    collection_summary,
    create_collection,
    document_summary,
    file_name,
    file_too_large,
    first_bytes_match,
    get_collection,
    get_document,
    kind_of,
    list_collections,
    list_documents,
    may_manage,
    remove_document,
    retry_document,
)
from fource.server.deps import Approved, Auth, database_of, settings_of, storage_of
from fource.server.errors import declared
from fource.server.routes.auth import migrated

router = APIRouter(prefix="/api/collections", tags=["knowledge"])


class OwnerOut(BaseModel):
    id: uuid.UUID
    name: str


class CollectionOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    classification: Classification
    owner: OwnerOut
    documents: int
    ingesting: int
    last_parsed_at: datetime | None


class CollectionList(BaseModel):
    collections: list[CollectionOut]
    may_create: bool


class CollectionIn(BaseModel):
    name: Annotated[str, AfterValidator(collection_name)]
    description: Annotated[str, AfterValidator(collection_description)] = ""
    classification: Classification = Classification.INTERNAL


class DocumentOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    size: int
    sha256: str
    state: DocumentState
    reason_code: ReasonCode | None  # why it failed; null unless it did, as `reason` is
    reason: str | None
    scan: ScanResult | None  # null until scanned
    ocr_pages: int | None  # null until the document is read
    added_at: datetime
    added_by: str  # the person's display name


class LimitsOut(BaseModel):
    """What an upload may be: the accepted extensions and the largest size."""

    kinds: list[str]
    max_bytes: int


class CollectionView(BaseModel):
    collection: CollectionOut
    documents: list[DocumentOut]
    limits: LimitsOut
    may_upload: bool


class UploadOut(BaseModel):
    document: DocumentOut
    duplicate: bool  # the collection already held this content


# The upload's body is the file itself. A form would be read before the guard has run.
_RAW_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


def _max_bytes(request: Request) -> int:
    return settings_of(request).knowledge_max_file_mb * 1024 * 1024


async def _first_bytes(body: AsyncIterator[bytes]) -> tuple[bytes, bool]:
    """The start of a body, and whether that is all of it."""
    head = bytearray()
    async for chunk in body:
        head += chunk
        if len(head) > SNIFF_BYTES:
            return bytes(head), False
    return bytes(head), True


async def _rejoined(head: bytes, rest: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    yield head
    async for chunk in rest:
        yield chunk


def document_out(summary: DocumentSummary) -> DocumentOut:
    document = summary.document
    return DocumentOut(
        id=document.id,
        name=summary.name,
        kind=document.kind,
        size=summary.size,
        sha256=document.sha256,
        state=summary.state,
        reason_code=summary.reason_code,
        reason=summary.reason,
        scan=None if document.scan is None else ScanResult(document.scan),
        ocr_pages=document.ocr_pages,
        added_at=document.created_at,
        added_by=summary.added_by,
    )


def collection_out(summary: CollectionSummary) -> CollectionOut:
    collection = summary.collection
    return CollectionOut(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        classification=Classification(collection.classification),
        owner=OwnerOut(id=collection.owner_id, name=summary.owner_name),
        documents=summary.documents,
        ingesting=summary.ingesting,
        last_parsed_at=summary.last_parsed_at,
    )


@router.get("", response_model=CollectionList, responses=declared(401, 403, 503))
async def list_collections_route(auth: Approved, request: Request) -> CollectionList:
    """The organisation's collections, by name. Any approved account may create one."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            found = await list_collections(session)
    return CollectionList(collections=[collection_out(each) for each in found], may_create=True)


@router.post(
    "",
    status_code=201,
    response_model=CollectionOut,
    responses=declared(401, 403, 409, 422, 503),
)
async def create_collection_route(
    body: CollectionIn, auth: Approved, request: Request
) -> CollectionOut:
    """A new collection, owned by whoever creates it."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            collection = await create_collection(
                session,
                name=body.name,
                description=body.description,
                classification=body.classification,
                owner=auth.user.id,
            )
            summary = await collection_summary(session, collection.id)
    return collection_out(summary)


@router.get(
    "/{collection_id}",
    response_model=CollectionView,
    responses=declared(401, 403, 404, 422, 503),
)
async def view_collection_route(
    collection_id: uuid.UUID, auth: Approved, request: Request
) -> CollectionView:
    """One collection, its documents, and whether this person may upload to it: its owner
    or an Admin."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            summary = await collection_summary(session, collection_id)
            documents = await list_documents(session, collection_id)
    extensions = [info.extension for info in KINDS.values()]
    return CollectionView(
        collection=collection_out(summary),
        documents=[document_out(each) for each in documents],
        limits=LimitsOut(kinds=extensions, max_bytes=_max_bytes(request)),
        may_upload=may_manage(summary.collection, auth.user.id, auth.user.roles),
    )


@router.post(
    "/{collection_id}/documents",
    status_code=201,
    response_model=UploadOut,
    responses={200: {"model": UploadOut, "description": "The collection already holds it"}}
    | declared(401, 403, 404, 413, 415, 422, 503),
    openapi_extra=_RAW_BODY,
)
async def upload_document_route(
    collection_id: uuid.UUID, name: str, auth: Approved, request: Request, response: Response
) -> UploadOut:
    """Adds the request's body to a collection as a file called `name`: its owner or an Admin.
    What can be refused from the name, the length and the first bytes is, before the rest of
    the body is read."""
    database, org_id = database_of(request), auth.payload.org_id
    with migrated():
        async with database.org_session(org_id) as session:
            collection = await get_collection(session, collection_id)
    if not may_manage(collection, auth.user.id, auth.user.roles):
        raise NotCollectionOwner("Only the collection's owner or an Admin may add to it.")
    kind = kind_of(file_name(name))
    if kind is None:
        taken = ", ".join(info.extension for info in KINDS.values())
        raise UnsupportedFileType(f"A collection takes these files: {taken}.")
    max_bytes = _max_bytes(request)
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > max_bytes:
        raise file_too_large(max_bytes)
    body = request.stream()
    head, complete = await _first_bytes(body)
    if not first_bytes_match(kind, head[:SNIFF_BYTES], complete=complete):
        raise UnsupportedFileType(f"This isn't a {KINDS[kind].extension} file inside.")
    with migrated():
        async with database.org_session(org_id) as session:
            added = await add_document(
                session,
                storage_of(request),
                collection,
                _rejoined(head, body),
                name=name,
                kind=kind,
                max_bytes=max_bytes,
                actor=auth.user.id,
            )
            summary = await document_summary(session, added.document.id)
    if added.duplicate:
        response.status_code = 200
    return UploadOut(document=document_out(summary), duplicate=added.duplicate)


async def _managed_document(
    session: AsyncSession, collection_id: uuid.UUID, document_id: uuid.UUID, auth: Auth
) -> None:
    """Refuses unless the person may manage the collection and the document is in it."""
    collection = await get_collection(session, collection_id)
    if not may_manage(collection, auth.user.id, auth.user.roles):
        raise NotCollectionOwner("Only the collection's owner or an Admin may change it.")
    await get_document(session, collection_id, document_id)


@router.post(
    "/{collection_id}/documents/{document_id}/retry",
    status_code=202,
    response_class=Response,
    responses=declared(401, 403, 404, 409, 422, 503),
)
async def retry_document_route(
    collection_id: uuid.UUID, document_id: uuid.UUID, auth: Approved, request: Request
) -> None:
    """Sends a failed document through ingest again: the collection's owner or an Admin."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            await _managed_document(session, collection_id, document_id, auth)
            await retry_document(session, document_id, actor=auth.user.id)


@router.delete(
    "/{collection_id}/documents/{document_id}",
    status_code=204,
    responses=declared(401, 403, 404, 422, 503),
)
async def remove_document_route(
    collection_id: uuid.UUID, document_id: uuid.UUID, auth: Approved, request: Request
) -> None:
    """Removes a document, its pages and its file: the collection's owner or an Admin."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            await _managed_document(session, collection_id, document_id, auth)
            await remove_document(session, storage_of(request), document_id, actor=auth.user.id)
