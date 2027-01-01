"""The hash that names a pack version's content, in the ledger and, later, under its
signatures."""

import hashlib
import json
from collections.abc import Iterable, Mapping

from fource.packs.reading import PackFile


def canonical_json(value: object) -> str:
    """One spelling of equal content: keys sorted and no spaces. Unlike `==`, it tells `true`
    from `1`."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def pack_sha256(manifest: Mapping[str, object], files: Iterable[PackFile]) -> str:
    """The SHA-256 of the sorted lines `<sha256>  <path>`, one per file, as `sha256sum` writes
    them. `pack.yaml` counts as what it says without `signatures`, in canonical JSON, so that
    signing a version leaves its hash alone."""
    content = {key: value for key, value in manifest.items() if key != "signatures"}
    manifest_sha256 = hashlib.sha256(canonical_json(content).encode()).hexdigest()
    lines = sorted(
        f"{manifest_sha256 if file.path == 'pack.yaml' else file.sha256}  {file.path}\n"
        for file in files
    )
    return hashlib.sha256("".join(lines).encode()).hexdigest()
