"""The pack tables: the versions an organisation has installed and their files.

Rows are never deleted, because ledger entries name a version by its pack id, version and hash,
and past work must still find the content it was checked against. A file is never changed either:
its bytes are what the hash and the signatures cover. A version's content stays as installed: a
later copy may only add signatures, and activating or retiring flips `active`.

The file model is `PackVersionFile`, since `PackFile` is a file as read from a folder.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from fource.db import Base, OrgScoped, UtcDateTime
from fource.identity import User


class PackVersion(OrgScoped, Base):
    """One installed version of a pack, and whether it is the active one.

    `manifest` is what `pack.yaml` says without `signatures`, which have their own column;
    `rule_packs` is the rule packs as parsed, in path order.
    """

    __tablename__ = "pack_versions"
    __table_args__ = (
        UniqueConstraint("org_id", "pack_id", "version"),
        CheckConstraint("kind IN ('sector', 'cross')", name="pack_versions_kind"),
        CheckConstraint("risk_tier BETWEEN 1 AND 3", name="pack_versions_risk_tier"),
        Index(
            "pack_versions_one_active",
            "org_id",
            "pack_id",
            unique=True,
            sqlite_where=text("active"),
            postgresql_where=text("active"),
        ),
    )

    pack_id: Mapped[str] = mapped_column(String(64))
    version: Mapped[str] = mapped_column(String(32))
    sha256: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    risk_tier: Mapped[int] = mapped_column(Integer)
    manifest: Mapped[dict[str, object]] = mapped_column(JSON)
    signatures: Mapped[dict[str, object]] = mapped_column(JSON)
    rule_packs: Mapped[list[dict[str, object]]] = mapped_column(JSON)
    file_count: Mapped[int] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column(Integer)
    # None for an install from the command line.
    installed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey(User.id), nullable=True)
    # The number of the first install's ledger entry, known only once the entry is appended.
    install_seq: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    activated_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    activated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey(User.id), nullable=True)


class PackVersionFile(OrgScoped, Base):
    """One file of an installed version, with its bytes."""

    __tablename__ = "pack_files"
    __table_args__ = (UniqueConstraint("version_id", "path"),)

    version_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey(PackVersion.id))
    path: Mapped[str] = mapped_column(String(255))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    content: Mapped[bytes] = mapped_column(LargeBinary)
