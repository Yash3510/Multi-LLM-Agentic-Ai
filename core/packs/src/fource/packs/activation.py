"""Activating an installed version, in one transaction under the organisation's lock, with its
ledger entry. A refusal writes nothing."""

import hashlib
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import now
from fource.db import lock_org
from fource.identity import Forbidden, Role, User
from fource.ledger import EntryType, append, user_actor
from fource.packs.checks import PackChecks, SignatureVerifier, StoredPack, Verified
from fource.packs.data import load_data
from fource.packs.errors import (
    PackAltered,
    PackNotFound,
    PackNotSigned,
    PackUnreadable,
    PackVersionActive,
    PackVersionNotFound,
)
from fource.packs.hashing import canonical_json, pack_sha256
from fource.packs.models import PackVersion, PackVersionFile
from fource.packs.reading import PackFile, contents_folders
from fource.packs.validate import rule_pack_paths
from fource.packs.versions import Version

# Who may turn a pack on or off, as the owner decided on 2026-12-27.
MAY_ACTIVATE = (Role.ADMIN, Role.PACK_APPROVER)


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
    verified = await _verified(session, stored, checks.verifier)
    row.active, row.activated_at, row.activated_by = True, now(), by
    refs = {
        "pack": pack_id,
        "pack_version": row.version,
        "pack_sha256": row.sha256,
        "author_key": verified.author_key,
        "approver_key": verified.approver_key,
        "tests": "0",
    }
    entry = await append(session, EntryType.PACK_ACTIVATE, actor=user_actor(by), refs=refs)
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
        raise PackNotFound("That pack is not installed.")
    if version is None:
        return max(versions, key=lambda row: Version.parse(row.version))
    for row in versions:
        if row.version == version:
            return row
    raise PackVersionNotFound(f"{pack_id} {version} is not installed.")


async def _unaltered(session: AsyncSession, row: PackVersion) -> StoredPack:
    """The version's stored files, once they still hash to its hash and every column taken
    from them still says what they say. `PackAltered` otherwise."""
    altered = PackAltered(
        f"The stored copy of {row.pack_id} {row.version} has changed since it was installed, "
        "so it can't be activated."
    )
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


async def _verified(
    session: AsyncSession, pack: StoredPack, verifier: SignatureVerifier
) -> Verified:
    # A pack is installable only with both (master plan), whatever the verifier would say.
    if not {"author", "approver"} <= pack.signatures.keys():
        raise PackNotSigned("This pack isn't signed by its author and an approver.")
    return await verifier.verify(session, pack)
