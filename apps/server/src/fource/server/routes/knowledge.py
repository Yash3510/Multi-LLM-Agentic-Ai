"""Collections of documents: every approved account reads them and may create one (ADR-0049)."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BaseModel

from fource.knowledge import (
    Classification,
    CollectionSummary,
    collection_description,
    collection_name,
    collection_summary,
    create_collection,
    list_collections,
)
from fource.server.deps import Approved, database_of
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
