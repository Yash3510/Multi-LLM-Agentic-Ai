"""Reads what an organisation has installed."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs.models import PackVersion
from fource.packs.versions import Version


@dataclass(frozen=True)
class Dependency:
    id: str
    version: str  # a range


@dataclass(frozen=True)
class Subject:
    id: str
    label: str


@dataclass(frozen=True)
class PackRole:
    id: str
    label: str
    core_role: str


@dataclass(frozen=True)
class Signature:
    key: str
    signed_at: str


@dataclass(frozen=True)
class Signatures:
    author: Signature | None
    approver: Signature | None


@dataclass(frozen=True)
class PackTests:
    """What is known of a version's tests. `total` counts the rule packs' tests. `none` means
    nothing in the version needs a runner. Results aren't stored, so the others are `not_run`
    until the version is active, which takes every test passing."""

    total: int
    state: Literal["none", "not_run", "passed"]


@dataclass(frozen=True)
class PackSummary:
    """One installed pack, as its active version says it, or its newest when none is active.
    Subject and role ids are namespaced, and labels are in `locale`, the pack's first."""

    id: str
    title: str
    summary: str
    kind: str
    risk_tier: int
    version: str
    active: bool
    versions_installed: int
    depends: tuple[Dependency, ...]
    locale: str
    subjects: tuple[Subject, ...]
    roles: tuple[PackRole, ...]
    signatures: Signatures
    verified: bool  # whether the signatures were checked: never, before WP-PK-03
    tests: PackTests


async def installed_versions(session: AsyncSession) -> list[PackVersion]:
    """Every installed version in the session's organisation, by pack id and then by version."""
    found = await session.scalars(select(PackVersion))
    return sorted(found, key=lambda row: (row.pack_id, Version.parse(row.version)))
