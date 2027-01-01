"""Reads what an organisation has installed."""

import uuid
from dataclasses import dataclass
from itertools import groupby
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs.ids import qualified
from fource.packs.models import PackVersion, PackVersionFile
from fource.packs.versions import Version

# The kinds the master plan names tests for, besides rules. They have no test format yet, so
# any file of one needs a runner.
_TESTED_FOLDERS = ("calculators", "documents", "workflows")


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


async def list_packs(session: AsyncSession) -> list[PackSummary]:
    """Every pack of the session's organisation, by id."""
    rows = await installed_versions(session)
    packs = [list(versions) for _, versions in groupby(rows, key=lambda row: row.pack_id)]
    shown = [_shown(versions) for versions in packs]
    paths = await _paths_to_test(session, shown)
    return [
        _summary(row, len(versions), paths.get(row.id, []))
        for row, versions in zip(shown, packs, strict=True)
    ]


def _shown(versions: list[PackVersion]) -> PackVersion:
    """The active version, or else the newest. `versions` are one pack's, oldest first."""
    return next((row for row in versions if row.active), versions[-1])


async def _paths_to_test(
    session: AsyncSession, rows: list[PackVersion]
) -> dict[uuid.UUID, list[str]]:
    """The file paths, never their bytes, of the versions that name a folder in
    `_TESTED_FOLDERS`, by version."""
    wanted = [row.id for row in rows if set(_TESTED_FOLDERS) & set(_contents(row))]
    found: dict[uuid.UUID, list[str]] = {}
    if wanted:
        columns = select(PackVersionFile.version_id, PackVersionFile.path)
        for version_id, path in await session.execute(
            columns.where(PackVersionFile.version_id.in_(wanted))
        ):
            found.setdefault(version_id, []).append(path)
    return found


def _contents(row: PackVersion) -> dict[str, str]:
    return cast("dict[str, str]", row.manifest.get("contents", {}))


def _tests(row: PackVersion, paths: list[str]) -> PackTests:
    folders = tuple(f for kind, f in _contents(row).items() if kind in _TESTED_FOLDERS)
    if not row.rule_packs and not any(path.startswith(folders) for path in paths):
        return PackTests(0, "none")
    total = sum(len(cast("list[object]", rules["tests"])) for rules in row.rule_packs)
    return PackTests(total, "passed" if row.active else "not_run")


def _label(label: str | dict[str, str], locale: str) -> str:
    """The label in `locale`, or the first one written."""
    if isinstance(label, str):
        return label
    return label.get(locale) or next(iter(label.values()))


def _signature(row: PackVersion, role: str) -> Signature | None:
    block = cast("dict[str, dict[str, str]]", row.signatures).get(role)
    return Signature(block["key"], block["signed_at"]) if block else None


def _summary(row: PackVersion, versions_installed: int, paths: list[str]) -> PackSummary:
    manifest = cast("dict[str, Any]", row.manifest)
    locale = manifest["locales"][0]
    return PackSummary(
        id=row.pack_id,
        title=manifest["title"],
        summary=manifest["summary"],
        kind=row.kind,
        risk_tier=row.risk_tier,
        version=row.version,
        active=row.active,
        versions_installed=versions_installed,
        depends=tuple(Dependency(d["id"], d["version"]) for d in manifest.get("depends", [])),
        locale=locale,
        subjects=tuple(
            Subject(qualified(row.pack_id, s["id"]), _label(s["label"], locale))
            for s in manifest.get("subjects", [])
        ),
        roles=tuple(
            PackRole(qualified(row.pack_id, r["id"]), _label(r["label"], locale), r["core_role"])
            for r in manifest.get("roles", [])
        ),
        signatures=Signatures(_signature(row, "author"), _signature(row, "approver")),
        verified=False,
        tests=_tests(row, paths),
    )
