"""Activating an installed version and retiring the active one, each in one transaction under
the organisation's lock, with its ledger entry. A refusal writes nothing."""

import hashlib
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import now
from fource.db import lock_org
from fource.identity import Forbidden, Role, User
from fource.ledger import EntryType, append, user_actor
from fource.packs.checks import (
    PackChecks,
    SignatureVerifier,
    StoredPack,
    TestOutcome,
    TestRunner,
    Verified,
    kinds_to_test,
)
from fource.packs.data import load_data
from fource.packs.errors import (
    PackAltered,
    PackNeededBy,
    PackNeeds,
    PackNotFound,
    PackNotSigned,
    PackRulesNotApproved,
    PackTestsCannotRun,
    PackTestsFailed,
    PackUnreadable,
    PackVersionActive,
    PackVersionNotFound,
)
from fource.packs.hashing import canonical_json, pack_sha256
from fource.packs.ids import require_storable
from fource.packs.models import PackVersion, PackVersionFile
from fource.packs.reading import PackFile, contents_folders
from fource.packs.validate import rule_pack_paths
from fource.packs.versions import Version, parse_range

# Who may turn a pack on or off, as the owner decided on 2026-12-27.
MAY_ACTIVATE = (Role.ADMIN, Role.PACK_APPROVER)
_NOT_INSTALLED = "That pack is not installed."
# For each kind that is tested: what its tests are called, and what brings their runner.
_TESTS = {
    "rules": ("rule", "the rule engine is built (WP-RL-01)"),
    "calculators": ("calculator", "the calculator engine is built (WP-CA-01)"),
    "documents": ("document", "evidence reading is built (WP-RD-01)"),
    "workflows": ("workflow", "workflows are built (WP-RT-03)"),
}


@dataclass(frozen=True)
class Changed:
    version: PackVersion
    ledger: int | None  # the entry's number, or None when there was nothing to change


async def activate_pack(
    session: AsyncSession,
    pack_id: str,
    *,
    version: str | None,
    by: uuid.UUID,
    checks: PackChecks,
) -> Changed:
    """Turns on `version` of `pack_id`, or the newest installed, for the user `by`, who is read
    again and must be an active Admin or Pack Approver (`Forbidden`). The active version again
    writes nothing. Call it first in its session: it takes the organisation's lock."""
    await lock_org(session)
    await _require_activator(session, by)
    require_storable(pack_id)
    found = await session.scalars(select(PackVersion).where(PackVersion.pack_id == pack_id))
    versions = list(found)
    row = _wanted(pack_id, versions, version)
    if row.active:
        return Changed(row, None)
    current = next((each for each in versions if each.active), None)
    if current:
        raise PackVersionActive(
            f"{pack_id} {current.version} is active. Retire it first, then activate {row.version}."
        )
    stored = await _unaltered(session, row)
    _require_approved_rules(stored)
    verified = await _verified(session, stored, checks.verifier)
    passed = _run_tests(stored, checks.runners)
    await _require_dependencies(session, stored)
    row.active, row.activated_at, row.activated_by = True, now(), by
    refs = {
        "pack": pack_id,
        "pack_version": row.version,
        "pack_sha256": row.sha256,
        "author_key": verified.author_key,
        "approver_key": verified.approver_key,
        "tests": str(passed),
    }
    entry = await append(session, EntryType.PACK_ACTIVATE, actor=user_actor(by), refs=refs)
    return Changed(row, entry.seq)


async def retire_pack(session: AsyncSession, pack_id: str, *, by: uuid.UUID) -> Changed:
    """Turns off the active version of `pack_id`, for the user `by`, who is read again as for
    activation. Refused while an active pack depends on it (`PackNeededBy`). A pack with no
    active version writes nothing and gives the one installed last. Call it first in its
    session: it takes the organisation's lock."""
    await lock_org(session)
    await _require_activator(session, by)
    require_storable(pack_id)
    found = await session.scalars(select(PackVersion).where(PackVersion.pack_id == pack_id))
    versions = list(found)
    row = next((each for each in versions if each.active), None)
    if row is None:
        if not versions:
            raise PackNotFound(_NOT_INSTALLED)
        # Not the highest number: a changed `version` column would then refuse a retire.
        return Changed(max(versions, key=lambda each: each.install_seq or 0), None)
    # Nothing is compared with the stored files: damage to them never keeps a pack on.
    await _require_no_dependents(session, pack_id)
    row.active, row.activated_at, row.activated_by = False, None, None
    refs = {"pack": pack_id, "pack_version": row.version, "pack_sha256": row.sha256}
    entry = await append(session, EntryType.PACK_RETIRE, actor=user_actor(by), refs=refs)
    return Changed(row, entry.seq)


async def read_stored(session: AsyncSession, version: PackVersion) -> StoredPack:
    """`version` as its stored files say it; `PackUnreadable` when they no longer read. It
    compares nothing with the row."""
    columns = select(PackVersionFile.path, PackVersionFile.content)
    found = await session.execute(columns.where(PackVersionFile.version_id == version.id))
    # Hashed from the bytes, never taken from the file's row.
    files = tuple(
        PackFile(path, content, hashlib.sha256(content).hexdigest())
        for path, content in sorted(found)
    )
    by_path = {file.path: file.data for file in files}
    loaded = load_data("pack.yaml", by_path.get("pack.yaml", b""))
    if not isinstance(loaded, dict):
        raise PackUnreadable(["pack.yaml: is not a mapping"])
    manifest = cast("dict[str, object]", loaded)
    manifest.pop("signatures", None)  # the column has them, and later copies add to it
    _, rules = contents_folders(manifest)
    paths = rule_pack_paths(by_path, {} if rules is None else {"rules": rules})
    return StoredPack(
        id=version.id,
        pack_id=version.pack_id,
        version=version.version,
        sha256=version.sha256,
        signatures=version.signatures,
        files=files,
        manifest=manifest,
        rule_packs=tuple(cast("dict[str, object]", load_data(p, by_path[p])) for p in paths),
    )


async def _require_activator(session: AsyncSession, by: uuid.UUID) -> None:
    """Reads the acting user afresh, under the lock, as a role change reads its Admin."""
    acting = await session.get(User, by, populate_existing=True)
    if acting is None or not acting.is_active or not set(acting.roles) & set(MAY_ACTIVATE):
        names = [role.value for role in MAY_ACTIVATE]
        raise Forbidden(f"This needs the {' or '.join(names)} role.", role=", ".join(names))


def _wanted(pack_id: str, versions: Sequence[PackVersion], version: str | None) -> PackVersion:
    if not versions:
        raise PackNotFound(_NOT_INSTALLED)
    if version is None:
        return max(versions, key=lambda row: _number(row.pack_id, row.version))
    for row in versions:
        if row.version == version:
            return row
    raise PackVersionNotFound(f"{pack_id} {version} is not installed.")


def _altered(pack_id: str, version: str, so: str = "it can't be activated") -> PackAltered:
    return PackAltered(
        f"The stored copy of {pack_id} {version} has changed since it was installed, so {so}."
    )


def _number(pack_id: str, version: str, so: str = "it can't be activated") -> Version:
    """A row's `version` column as a version. The server may update the column, so one that
    is no version was changed after installing: `PackAltered`."""
    try:
        return Version.parse(version)
    except ValueError:
        raise _altered(pack_id, version, so) from None


async def _unaltered(session: AsyncSession, row: PackVersion) -> StoredPack:
    """The version's stored files, once they still hash to its hash and every column taken
    from them still says what they say. `PackAltered` otherwise."""
    altered = _altered(row.pack_id, row.version)
    try:
        stored = await read_stored(session, row)
    except PackUnreadable:
        raise altered from None
    columns = [row.pack_id, row.version, row.kind, row.risk_tier, row.manifest, row.rule_packs]
    said = [stored.manifest.get(key) for key in ("id", "version", "kind", "risk_tier")]
    said += [stored.manifest, stored.rule_packs]
    if pack_sha256(stored.manifest, stored.files) != row.sha256 or (
        canonical_json(columns) != canonical_json(said)
    ):
        raise altered
    return stored


def _require_approved_rules(pack: StoredPack) -> None:
    for rules in pack.rule_packs:
        if "approved_by" not in rules:  # the schema: "Required before activation"
            name = cast("str", rules["pack"]).partition("/")[2]
            raise PackRulesNotApproved(
                f"Rule pack {name} has no approver yet, so this pack can't be activated."
            )


async def _verified(
    session: AsyncSession, pack: StoredPack, verifier: SignatureVerifier
) -> Verified:
    # A pack is installable only with both (master plan), whatever the verifier would say.
    if not {"author", "approver"} <= pack.signatures.keys():
        raise PackNotSigned("This pack isn't signed by its author and an approver.")
    return await verifier.verify(session, pack)


def _run_tests(pack: StoredPack, runners: Mapping[str, TestRunner]) -> int:
    """How many tests passed, when every kind that is tested has run and none failed. A test
    that couldn't run never counts as a pass."""
    contents = cast("dict[str, str]", pack.manifest.get("contents", {}))
    needed = kinds_to_test(contents, bool(pack.rule_packs), (file.path for file in pack.files))
    for kind in needed:
        if kind not in runners:
            name, missing = _TESTS[kind]
            raise PackTestsCannotRun(f"This pack's {name} tests can't run until {missing}.")
    outcomes: list[TestOutcome] = []
    for kind in needed:
        found = runners[kind].run(pack)
        if not found:
            raise PackTestsCannotRun(
                f"This pack's {_TESTS[kind][0]} tests gave no result, so it can't be activated."
            )
        outcomes += found
    failed = [outcome.name for outcome in outcomes if not outcome.passed]
    if failed:
        raise PackTestsFailed(
            f"This pack fails {len(failed)} of its {len(outcomes)} tests: {', '.join(failed)}."
        )
    return len(outcomes)


async def _require_dependencies(session: AsyncSession, pack: StoredPack) -> None:
    """Each pack in `depends` is active here at a version in its range. A cycle never can be,
    since each pack of it waits for another."""
    columns = select(PackVersion.pack_id, PackVersion.version).where(PackVersion.active)
    found = await session.execute(columns)
    active = {pack_id: version for pack_id, version in found}
    held = "a pack that needs it can't be activated"
    unmet = [
        f"{needed['id']} {needed['version']}"
        for needed in cast("list[dict[str, str]]", pack.manifest.get("depends", []))
        if needed["id"] not in active
        or not parse_range(needed["version"]).accepts(
            _number(needed["id"], active[needed["id"]], held)
        )
    ]
    if unmet:
        raise PackNeeds(f"Activate {' and '.join(unmet)} first.")


async def _require_no_dependents(session: AsyncSession, pack_id: str) -> None:
    """No active pack names `pack_id` in `depends`, as its manifest column says it, which
    activation matched against its files."""
    columns = select(PackVersion.pack_id, PackVersion.manifest).where(PackVersion.active)
    needing = sorted(
        other
        for other, manifest in await session.execute(columns)
        if any(
            needed["id"] == pack_id
            for needed in cast("list[dict[str, str]]", manifest.get("depends", []))
        )
    )
    if needing:
        needs, them = ("needs", "that") if len(needing) == 1 else ("need", "those")
        raise PackNeededBy(f"{' and '.join(needing)} {needs} it. Retire {them} first.")
