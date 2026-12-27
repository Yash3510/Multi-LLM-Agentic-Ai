"""Installs a pack version in an organisation: its row, its files and its ledger entry, all in
the caller's transaction. A version's content is never replaced; a later copy may only add
signatures."""

import uuid
from dataclasses import dataclass
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.db import lock_org
from fource.ledger import SYSTEM, Entry, EntryType, append, user_actor
from fource.packs.errors import PackSignatureConflict, PackVersionConflict
from fource.packs.models import PackVersion, PackVersionFile
from fource.packs.validate import LoadedPack


@dataclass(frozen=True)
class Installed:
    """The installed version and what this call did to it."""

    version: PackVersion
    change: Literal["new", "signatures", "none"]
    # For "signatures", who signed the blocks that were added: author, approver or both.
    added: tuple[str, ...] = ()


async def install_pack(
    session: AsyncSession, pack: LoadedPack, *, by: uuid.UUID | None
) -> Installed:
    """Installs `pack` in the session's organisation, by the user `by`, or by the server's
    operator when there is none. The same content again changes nothing, or adds the signatures
    the installed version lacks; a block other than the installed one is `PackSignatureConflict`,
    and other content under an installed version is `PackVersionConflict`. Call it first in its
    session: it takes the organisation's lock, so that installs at once take turns."""
    await lock_org(session)
    pack_id = cast("str", pack.manifest["id"])
    version = cast("str", pack.manifest["version"])
    stored = await session.scalar(
        select(PackVersion).where(PackVersion.pack_id == pack_id, PackVersion.version == version)
    )
    if stored is None:
        return Installed(await _insert(session, pack, by), "new")
    if stored.sha256 != pack.sha256:
        raise PackVersionConflict(
            f"{pack_id} {version} is already installed with other content. "
            "Give the changed pack a new version."
        )
    signatures = cast("dict[str, object]", pack.manifest.get("signatures", {}))
    added = await _add_signatures(session, stored, signatures, by)
    return Installed(stored, "signatures" if added else "none", added)


async def _add_signatures(
    session: AsyncSession, row: PackVersion, offered: dict[str, object], by: uuid.UUID | None
) -> tuple[str, ...]:
    """Adds the blocks `row` lacks, with an entry, and returns their roles. A block it has is
    never changed, and one the offered copy lacks stays."""
    for role, block in offered.items():
        if row.signatures.get(role, block) != block:
            raise PackSignatureConflict(
                f"{row.pack_id} {row.version} is already installed with another {role}'s signature."
            )
    added = tuple(role for role in offered if role not in row.signatures)
    if added:
        row.signatures = {**row.signatures, **offered}
        await _record(session, row, by)
    return added


async def _insert(session: AsyncSession, pack: LoadedPack, by: uuid.UUID | None) -> PackVersion:
    manifest = pack.manifest
    row = PackVersion(
        pack_id=cast("str", manifest["id"]),
        version=cast("str", manifest["version"]),
        sha256=pack.sha256,
        kind=cast("str", manifest["kind"]),
        risk_tier=cast("int", manifest["risk_tier"]),
        manifest={key: value for key, value in manifest.items() if key != "signatures"},
        signatures=cast("dict[str, object]", manifest.get("signatures", {})),
        rule_packs=list(pack.rule_packs),
        file_count=len(pack.files),
        size_bytes=sum(len(file.data) for file in pack.files),
        installed_by=by,
    )
    row.install_seq = (await _record(session, row, by)).seq
    session.add(row)
    await session.flush()  # first, since no relationship orders the files after their version
    session.add_all(
        PackVersionFile(
            version_id=row.id,
            path=file.path,
            size=len(file.data),
            sha256=file.sha256,
            content=file.data,
        )
        for file in pack.files
    )
    await session.flush()
    return row


async def _record(session: AsyncSession, row: PackVersion, by: uuid.UUID | None) -> Entry:
    """The `pack.install` entry: ids, the hash and key ids, never a title or a summary."""
    signed = cast("dict[str, dict[str, str]]", row.signatures)
    refs = {
        "pack": row.pack_id,
        "pack_version": row.version,
        "pack_sha256": row.sha256,
        "files": str(row.file_count),
        # A ref holds text, so an absent signature's key is "", which no signature's key can be.
        "author_key": signed.get("author", {}).get("key", ""),
        "approver_key": signed.get("approver", {}).get("key", ""),
    }
    actor = SYSTEM if by is None else user_actor(by)
    return await append(session, EntryType.PACK_INSTALL, actor=actor, refs=refs)
