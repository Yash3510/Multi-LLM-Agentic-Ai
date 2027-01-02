"""Every id is written `<pack-id>/<local-id>` outside its pack, so ids from different packs
never meet. No table holds them: they are computed from the manifest."""

from collections.abc import Mapping
from typing import cast

from fource.packs.errors import PackNotFound


def require_storable(pack_id: str) -> None:
    """`PackNotFound` for an id with a NUL: PostgreSQL text can't hold one, so no such pack
    was ever installed, and a query for it would fail."""
    if "\x00" in pack_id:
        raise PackNotFound("That pack is not installed.")


def qualified(pack_id: str, local_id: str) -> str:
    """A pack's id of a subject, a role or a rule pack, with the pack's own in front."""
    return f"{pack_id}/{local_id}"


def namespaced(
    pack_id: str, manifest: Mapping[str, object], key: str
) -> tuple[dict[str, object], ...]:
    """The manifest's `subjects` or `roles`, as `key` says, each id namespaced."""
    declared = cast("list[dict[str, str]]", manifest.get(key, []))
    return tuple({**item, "id": qualified(pack_id, item["id"])} for item in declared)
