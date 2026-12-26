"""The knowledge tables: collections, their documents and the pages read from them (ADR-0049).

Collections and documents are never deleted, because ledger entries name them by id: removing a
document marks its row. Its pages are only what reading it left behind, so they may be deleted.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from fource.db import Base, OrgScoped, UtcDateTime
from fource.identity import User
from fource.knowledge.values import (
    Classification,
    DocumentState,
    PageSource,
    ReasonCode,
    ScanResult,
)
from fource.storage import StoredFile

NAME_LENGTH = 100
DESCRIPTION_LENGTH = 1000


def _one_of(column: str, values: type[StrEnum]) -> str:
    """A CHECK's condition. NULL passes it, so a nullable column stays nullable."""
    listed = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({listed})"


# The partial index's condition, as text, written alike for both engines.
_LIVE_SQL = "removed_at IS NULL AND state <> 'failed'"


class Collection(OrgScoped, Base):
    """A named set of documents. Its creator owns it."""

    __tablename__ = "collections"
    __table_args__ = (
        UniqueConstraint("org_id", "name"),
        CheckConstraint(
            _one_of("classification", Classification), name="collections_classification"
        ),
    )

    name: Mapped[str] = mapped_column(String(NAME_LENGTH))
    description: Mapped[str] = mapped_column(String(DESCRIPTION_LENGTH), default="")
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey(User.id))
    classification: Mapped[str] = mapped_column(String(16), default=Classification.INTERNAL)


class Document(OrgScoped, Base):
    """One file in a collection and how far reading it has got.

    A collection holds each content once: `documents_live_content` refuses a second document
    with the same hash while the first is neither removed nor failed.
    """

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(_one_of("classification", Classification), name="documents_classification"),
        CheckConstraint(_one_of("state", DocumentState), name="documents_state"),
        CheckConstraint(_one_of("reason_code", ReasonCode), name="documents_reason_code"),
        CheckConstraint(_one_of("scan", ScanResult), name="documents_scan"),
        Index(
            "documents_live_content",
            "org_id",
            "collection_id",
            "sha256",
            unique=True,
            sqlite_where=text(_LIVE_SQL),
            postgresql_where=text(_LIVE_SQL),
        ),
    )

    collection_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey(Collection.id))
    file_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey(StoredFile.id))
    kind: Mapped[str] = mapped_column(String(16))
    sha256: Mapped[str] = mapped_column(String(64))
    # None takes the collection's level; where both are set the higher applies (§7.5).
    classification: Mapped[str | None] = mapped_column(String(16), nullable=True)
    state: Mapped[str] = mapped_column(String(16), default=DocumentState.SCANNING)
    reason_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    scan: Mapped[str | None] = mapped_column(String(16), nullable=True)
    scanner_version: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Kept for an administrator: never in a ledger entry, a reason or the API.
    scan_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reader: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reader_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    text_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    added_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey(User.id))
    parsed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    removed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey(User.id), nullable=True)


class DocumentPage(OrgScoped, Base):
    """One page as it was read: its size, its text, and the text in positioned blocks, which
    chunking and provenance need."""

    __tablename__ = "document_pages"
    __table_args__ = (
        UniqueConstraint("document_id", "number"),
        CheckConstraint(_one_of("source", PageSource), name="document_pages_source"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey(Document.id))
    number: Mapped[int] = mapped_column(Integer)
    width: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    blocks: Mapped[list[dict[str, object]]] = mapped_column(JSON)
