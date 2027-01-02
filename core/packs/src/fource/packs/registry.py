"""Reads what an organisation has installed."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs.checks import FILE_TESTED_KINDS, kinds_to_test
from fource.packs.errors import PackNotFound
from fource.packs.ids import namespaced, qualified, require_storable
from fource.packs.models import PackVersion, PackVersionFile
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


@dataclass(frozen=True)
class RuleSummary:
    id: str  # local to its rule pack
    type: str
    parameter: str
    clauses: tuple[str, ...]  # every clause its outcomes name


@dataclass(frozen=True)
class RulePackSummary:
    id: str  # namespaced, as the rule pack writes it
    title: str
    effective_from: str
    approved: bool  # whether it names an approver, which activation asks for
    missing_reading: str
    tests: int
    rules: tuple[RuleSummary, ...]


@dataclass(frozen=True)
class VersionSummary:
    version: str
    sha256: str
    installed_at: datetime
    ledger: int | None  # the number of the entry that installed it
    active: bool


@dataclass(frozen=True)
class PackDetail(PackSummary):
    """One pack in full: its summary, and what only its own page shows."""

    locales: tuple[str, ...]
    min_profile: str | None
    sha256: str
    rule_packs: tuple[RulePackSummary, ...]
    versions: tuple[VersionSummary, ...]  # newest first


@dataclass(frozen=True)
class ActivePack:
    """A pack that is on, for the code that uses packs. It holds no file's bytes: `manifest`
    and `rule_packs` are the columns, which activation matched against the files."""

    id: str
    version: str
    sha256: str
    manifest: dict[str, object]  # without `signatures`
    rule_packs: tuple[dict[str, object], ...]  # in path order

    @property
    def subjects(self) -> tuple[dict[str, object], ...]:
        """The manifest's subjects, each id namespaced."""
        return namespaced(self.id, self.manifest, "subjects")

    @property
    def roles(self) -> tuple[dict[str, object], ...]:
        """The manifest's roles, each id namespaced."""
        return namespaced(self.id, self.manifest, "roles")


async def active_packs(session: AsyncSession) -> list[ActivePack]:
    """The active packs of the session's organisation, by id."""
    columns = select(PackVersion).where(PackVersion.active).order_by(PackVersion.pack_id)
    return [
        ActivePack(row.pack_id, row.version, row.sha256, row.manifest, tuple(row.rule_packs))
        for row in await session.scalars(columns)
    ]


async def installed_versions(session: AsyncSession) -> list[PackVersion]:
    """Every installed version in the session's organisation, by pack id and then by version.
    A row whose `version` column isn't a version comes first, as the oldest."""
    found = await session.scalars(select(PackVersion))
    return sorted(found, key=lambda row: (row.pack_id, _order(row)))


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


async def pack_detail(session: AsyncSession, pack_id: str) -> PackDetail:
    """One pack of the session's organisation, or `PackNotFound`."""
    require_storable(pack_id)
    found = await session.scalars(select(PackVersion).where(PackVersion.pack_id == pack_id))
    versions = sorted(found, key=_order)
    if not versions:
        raise PackNotFound("That pack is not installed.")
    row = _shown(versions)
    paths = await _paths_to_test(session, [row])
    manifest = cast("dict[str, Any]", row.manifest)
    return PackDetail(
        **vars(_summary(row, len(versions), paths.get(row.id, []))),
        locales=tuple(manifest["locales"]),
        min_profile=manifest.get("min_profile"),
        sha256=row.sha256,
        rule_packs=tuple(_rule_pack(cast("dict[str, Any]", rules)) for rules in row.rule_packs),
        versions=tuple(
            VersionSummary(v.version, v.sha256, v.created_at, v.install_seq, v.active)
            for v in reversed(versions)
        ),
    )


def _order(row: PackVersion) -> Version:
    """Where a row comes among its pack's versions. The server may update the column, so one
    that is no version comes first, as the oldest, rather than failing the read."""
    try:
        return Version.parse(row.version)
    except ValueError:
        return Version(-1)


def _shown(versions: list[PackVersion]) -> PackVersion:
    """The active version, or else the newest. `versions` are one pack's, oldest first."""
    return next((row for row in versions if row.active), versions[-1])


async def _paths_to_test(
    session: AsyncSession, rows: list[PackVersion]
) -> dict[uuid.UUID, list[str]]:
    """The file paths, never their bytes, of the versions whose `contents` names a
    kind in `FILE_TESTED_KINDS`, by version."""
    wanted = [row.id for row in rows if set(FILE_TESTED_KINDS) & set(_contents(row))]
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
    if not kinds_to_test(_contents(row), bool(row.rule_packs), paths):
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


def _rule_pack(rules: dict[str, Any]) -> RulePackSummary:
    return RulePackSummary(
        id=rules["pack"],
        title=rules["title"],
        effective_from=rules["effective_from"],
        approved="approved_by" in rules,
        missing_reading=rules["missing_reading"],
        tests=len(rules["tests"]),
        rules=tuple(
            RuleSummary(rule["id"], rule["type"], rule["parameter"], _clauses(rule))
            for rule in rules["rules"]
        ),
    )


def _clauses(rule: dict[str, Any]) -> tuple[str, ...]:
    """Every clause the rule's outcomes name, each once, in the order the rule types give them.
    The places are listed, since an expression's inputs may have any name, `clause` too."""
    outcomes = [*rule.get("bands", []), *rule.get("values", []), *rule.get("matrix", [])]
    outcomes += [rule[key] for key in ("present", "absent", "pass", "fail", "else") if key in rule]
    return tuple(dict.fromkeys(outcome["clause"] for outcome in outcomes))
