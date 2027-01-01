"""Every id is written `<pack-id>/<local-id>` outside its pack, so ids from different packs
never meet. No table holds them: they are computed from the manifest."""

from collections.abc import Mapping
from typing import cast


def qualified(pack_id: str, local_id: str) -> str:
    """A pack's id of a subject, a role or a rule pack, with the pack's own in front."""
    return f"{pack_id}/{local_id}"


def namespaced(
    pack_id: str, manifest: Mapping[str, object], key: str
) -> tuple[dict[str, object], ...]:
    """The manifest's `subjects` or `roles`, as `key` says, each id namespaced."""
    declared = cast("list[dict[str, str]]", manifest.get(key, []))
    return tuple({**item, "id": qualified(pack_id, item["id"])} for item in declared)
