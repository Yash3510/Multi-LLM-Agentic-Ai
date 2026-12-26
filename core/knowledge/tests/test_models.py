import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from fource.common import new_id
from fource.db import Base, Database
from fource.identity import User
from fource.knowledge import Collection, Document, DocumentPage, DocumentState
from fource.storage import StoredFile

pytestmark = pytest.mark.anyio
Orgs = tuple[Database, uuid.UUID, uuid.UUID]
SHA = "a" * 64


async def add(database: Database, org_id: uuid.UUID, row: Base) -> None:
    """One row in its own transaction, so a refused one leaves the rest in place."""
    async with database.org_session(org_id) as session:
        session.add(row)


async def a_user(database: Database, org_id: uuid.UUID) -> uuid.UUID:
    user_id = new_id()
    email = f"{user_id.hex}@example.com"
    await add(database, org_id, User(id=user_id, email=email, password_hash="x"))
    return user_id


async def a_collection(
    database: Database, org_id: uuid.UUID, name: str, classification: str = "INTERNAL"
) -> uuid.UUID:
    collection_id = new_id()
    await add(
        database,
        org_id,
        Collection(
            id=collection_id,
            name=name,
            owner_id=await a_user(database, org_id),
            classification=classification,
        ),
    )
    return collection_id


async def a_document(
    database: Database, org_id: uuid.UUID, collection_id: uuid.UUID, **values: object
) -> uuid.UUID:
    file_id, document_id = new_id(), new_id()
    stored = StoredFile(
        id=file_id,
        name="notes.txt",
        content_type="text/plain",
        size=1,
        sha256=SHA,
        created_by="system",
    )
    await add(database, org_id, stored)
    row = Document(
        id=document_id,
        collection_id=collection_id,
        file_id=file_id,
        kind="txt",
        sha256=SHA,
        added_by=await a_user(database, org_id),
    )
    for column, value in values.items():
        setattr(row, column, value)
    await add(database, org_id, row)
    return document_id


async def test_a_collection_name_is_unique_within_an_organisation(orgs: Orgs) -> None:
    database, first, second = orgs
    await a_collection(database, first, "Manuals")
    await a_collection(database, second, "Manuals")
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await a_collection(database, first, "Manuals")


async def test_a_classification_is_one_of_the_four_levels(orgs: Orgs) -> None:
    database, first, _ = orgs
    for level in ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"):
        await a_collection(database, first, level, classification=level)
    with pytest.raises(IntegrityError, match="collections_classification"):
        await a_collection(database, first, "Other", classification="SECRET")
    collection_id = await a_collection(database, first, "Manuals")
    with pytest.raises(IntegrityError, match="documents_classification"):
        await a_document(database, first, collection_id, classification="SECRET")


async def test_one_live_document_per_content_in_a_collection(orgs: Orgs) -> None:
    database, first, _ = orgs
    collection_id = await a_collection(database, first, "Manuals")
    await a_document(database, first, await a_collection(database, first, "Other"))
    # Failed and removed documents don't hold their content's place.
    await a_document(database, first, collection_id, state=DocumentState.FAILED)
    await a_document(database, first, collection_id, removed_at=datetime.now(UTC))
    await a_document(database, first, collection_id)
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await a_document(database, first, collection_id)


async def test_a_page_number_is_unique_within_a_document(orgs: Orgs) -> None:
    database, first, _ = orgs
    collection_id = await a_collection(database, first, "Manuals")
    document_id = await a_document(database, first, collection_id)

    def page(number: int) -> DocumentPage:
        return DocumentPage(
            document_id=document_id,
            number=number,
            width=595.0,
            height=842.0,
            source="text",
            text="A line",
            blocks=[],
        )

    await add(database, first, page(1))
    await add(database, first, page(2))
    with pytest.raises(IntegrityError, match="UNIQUE"):
        await add(database, first, page(1))
