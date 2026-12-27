"""The kinds of file a collection takes: told by the name's extension, then checked against
the first bytes before anything is stored. A file that passes and still opens badly is failed
by its reader."""

import codecs
from dataclasses import dataclass
from typing import Literal

Kind = Literal["txt", "md", "csv", "pdf"]


@dataclass(frozen=True)
class KindInfo:
    extension: str
    content_type: str  # what the file is stored as, whatever the upload called it


KINDS: dict[Kind, KindInfo] = {
    "txt": KindInfo(".txt", "text/plain"),
    "md": KindInfo(".md", "text/markdown"),
    "csv": KindInfo(".csv", "text/csv"),
    "pdf": KindInfo(".pdf", "application/pdf"),
}
# How much of the start of a file is looked at.
SNIFF_BYTES = 64 * 1024


def kind_of(name: str) -> Kind | None:
    """The kind a file's name says it is, whatever its case, or None."""
    lowered = name.lower()
    return next((kind for kind, info in KINDS.items() if lowered.endswith(info.extension)), None)


def first_bytes_match(kind: Kind, head: bytes, *, complete: bool) -> bool:
    """Whether a file's first bytes fit its kind; `complete` says `head` is the whole file.
    A PDF starts with its signature; every other kind is text: UTF-8 with no NUL."""
    if kind == "pdf":
        return head.startswith(b"%PDF-")
    if b"\0" in head:
        return False
    try:
        # Short of the whole file, a character cut where the head ends is kept back, not refused.
        codecs.getincrementaldecoder("utf-8")().decode(head, final=complete)
    except UnicodeDecodeError:
        return False
    return True
