"""Every id is written `<pack-id>/<local-id>` outside its pack, so ids from different packs
never meet. No table holds them: they are computed from the manifest."""


def qualified(pack_id: str, local_id: str) -> str:
    """A pack's id of a subject, a role or a rule pack, with the pack's own in front."""
    return f"{pack_id}/{local_id}"
