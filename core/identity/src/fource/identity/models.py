import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from fource.db import Base, OrgScoped, UtcDateTime

EMAIL_LENGTH = 320
DISPLAY_NAME_LENGTH = 200
Signup = Literal["approval", "off"]


class User(OrgScoped, Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("org_id", "email"),)

    email: Mapped[str] = mapped_column(String(EMAIL_LENGTH))
    display_name: Mapped[str] = mapped_column(String(DISPLAY_NAME_LENGTH), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_signins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    last_signin_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    # Every token carries it, so raising it ends the account's sessions (ADR-0048, point 11).
    token_version: Mapped[int] = mapped_column(Integer, default=0)


class RevokedToken(OrgScoped, Base):
    """A signed-out token, kept until it would have expired anyway."""

    __tablename__ = "revoked_tokens"

    token_id: Mapped[uuid.UUID] = mapped_column(Uuid, unique=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)


class OrgSettings(OrgScoped, Base):
    """An organisation's settings, which its Admins change: one row, made the first time one
    changes; until then each has its default. The first is the sign-up switch (ADR-0048,
    point 5)."""

    __tablename__ = "org_settings"
    __table_args__ = (
        UniqueConstraint("org_id"),
        CheckConstraint("signup IN ('approval', 'off')", name="org_settings_signup"),
    )

    signup: Mapped[str] = mapped_column(String(16), default="approval")
