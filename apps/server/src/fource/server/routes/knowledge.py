"""Collections of documents: every approved account reads them and may create one (ADR-0049)."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BaseModel

from fource.knowledge import (
    Classification,
    CollectionSummary,
    DocumentState,
    ReasonCode,
    ScanResult,
    collection_description,
    collection_name,
    collection_summary,
    create_collection,
    list_collections,
    may_manage,
)
from fource.server.deps import Approved, database_of, settings_of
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
    """One collection, and whether this person may upload to it: its owner or an Admin."""
    with migrated():
        async with database_of(request).org_session(auth.payload.org_id) as session:
            summary = await collection_summary(session, collection_id)
    # Nothing adds a document yet, so there is none to list and no kind of file to accept.
    max_bytes = settings_of(request).storage_max_file_mb * 1024 * 1024
    return CollectionView(
        collection=collection_out(summary),
        documents=[],
        limits=LimitsOut(kinds=[], max_bytes=max_bytes),
        may_upload=may_manage(summary.collection, auth.user.id, auth.user.roles),
    )
