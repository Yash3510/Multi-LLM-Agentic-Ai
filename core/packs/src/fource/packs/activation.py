"""Reads an installed version back from its stored files, for activation to check."""

import hashlib
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fource.packs.checks import StoredPack
from fource.packs.data import load_data
from fource.packs.errors import PackUnreadable
from fource.packs.models import PackVersion, PackVersionFile
from fource.packs.reading import PackFile, contents_folders
from fource.packs.validate import rule_pack_paths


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
