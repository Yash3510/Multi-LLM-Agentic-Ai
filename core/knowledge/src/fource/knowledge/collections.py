"""Collections: any approved account makes one and owns it (ADR-0049). Every function runs in
the caller's organisation session; the caller commits."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import lock_org, org_of
from fource.knowledge.errors import CollectionNameTaken
from fource.knowledge.models import DESCRIPTION_LENGTH, NAME_LENGTH, Collection
from fource.knowledge.values import Classification
from fource.ledger import EntryType, append, user_actor


def collection_name(name: str) -> str:
    """The name as it is kept, trimmed; ValueError when it can't be a collection's name."""
    name = name.strip()
    if not 0 < len(name) <= NAME_LENGTH or not name.isprintable():
        raise ValueError(f"a collection name is 1 to {NAME_LENGTH} printable characters")
    return name


def collection_description(description: str) -> str:
    """The description as it is kept, trimmed; it may run over several lines."""
    description = description.strip()
    plain = all(char.isprintable() or char in "\n\r\t" for char in description)
    if len(description) > DESCRIPTION_LENGTH or not plain:
        raise ValueError(f"a description is at most {DESCRIPTION_LENGTH} characters of plain text")
    return description


async def create_collection(
    session: AsyncSession,
    *,
    name: str,
    description: str,
    classification: Classification,
    owner: uuid.UUID,
) -> Collection:
    """A new collection and its ledger entry, which holds its id and level, never its name."""
    name, description = collection_name(name), collection_description(description)
    # The lock makes the look and the insert one step, so of two calls with one name the second
    # finds it. A savepoint around the insert wouldn't do instead: on SQLite one opened before
    # any write is committed by its release, whatever the caller then does.
    await lock_org(session)
    named = select(Collection.id).where(
        Collection.org_id == org_of(session), Collection.name == name
    )
    if await session.scalar(named) is not None:
        raise CollectionNameTaken("There is already a collection with that name.")
    collection = Collection(
        name=name, description=description, classification=classification, owner_id=owner
    )
    session.add(collection)
    await session.flush()
    await append(
        session,
        EntryType.KNOWLEDGE_COLLECTION_CREATE,
        actor=user_actor(owner),
        refs={"collection": str(collection.id), "classification": classification.value},
    )
    return collection
