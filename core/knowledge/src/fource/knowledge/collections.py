"""Collections: any approved account makes one and owns it (ADR-0049). Every function runs in
the caller's organisation session; the caller commits."""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import lock_org, org_of
from fource.identity import Role, User
from fource.jobs import Job, JobState
from fource.knowledge.errors import CollectionNameTaken, CollectionNotFound
from fource.knowledge.models import DESCRIPTION_LENGTH, NAME_LENGTH, Collection, Document
from fource.knowledge.values import Classification, DocumentState
from fource.ledger import EntryType, append, user_actor

_NOT_FOUND = "There is no such collection."


@dataclass(frozen=True)
class CollectionSummary:
    """A collection as a list shows it. Removed documents are counted nowhere."""

    collection: Collection
    owner_name: str
    documents: int  # read: the parsed ones
    ingesting: int  # still being scanned or read
    last_parsed_at: datetime | None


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


async def get_collection(session: AsyncSession, collection_id: uuid.UUID) -> Collection:
    """The collection in the session's organisation: another organisation's id finds nothing.
    The filter is explicit, so the boundary doesn't rest on the session's confinement alone."""
    collection = await session.scalar(
        select(Collection).where(
            Collection.id == collection_id, Collection.org_id == org_of(session)
        )
    )
    if collection is None:
        raise CollectionNotFound(_NOT_FOUND)
    return collection


def _summaries(org_id: uuid.UUID) -> Select[Collection, str, int, int, datetime | None]:
    parsed = Document.state == DocumentState.PARSED
    reading = and_(
        Document.state.in_([DocumentState.SCANNING, DocumentState.PARSING]),
        # As `effective_state` says: a job that has failed for good is reading nothing.
        Job.state.is_distinct_from(JobState.FAILED),
    )
    live = and_(
        Document.collection_id == Collection.id,
        Document.org_id == Collection.org_id,
        Document.removed_at.is_(None),
    )
    return (
        select(
            Collection,
            User.display_name,
            func.count(Document.id).filter(parsed),
            func.count(Document.id).filter(reading),
            func.max(Document.parsed_at).filter(parsed),
        )
        .join(User, User.id == Collection.owner_id)
        .outerjoin(Document, live)
        .outerjoin(Job, and_(Job.id == Document.job_id, Job.org_id == Document.org_id))
        .where(Collection.org_id == org_id)
        .group_by(Collection.id, User.display_name)
    )


async def collection_summary(session: AsyncSession, collection_id: uuid.UUID) -> CollectionSummary:
    query = _summaries(org_of(session)).where(Collection.id == collection_id)
    row = (await session.execute(query)).one_or_none()
    if row is None:
        raise CollectionNotFound(_NOT_FOUND)
    return CollectionSummary(*row)


async def list_collections(session: AsyncSession) -> list[CollectionSummary]:
    """Every collection of the organisation, by name whatever its case. Sorted here rather than
    by the database, so SQLite and PostgreSQL give the same order whatever their collation."""
    rows = await session.execute(_summaries(org_of(session)))
    return sorted(
        (CollectionSummary(*row) for row in rows),
        key=lambda found: (found.collection.name.casefold(), found.collection.name),
    )


def may_manage(collection: Collection, user_id: uuid.UUID, roles: Iterable[str]) -> bool:
    """Whether a person may add to and remove from the collection: its owner, or an Admin."""
    return collection.owner_id == user_id or Role.ADMIN in roles
