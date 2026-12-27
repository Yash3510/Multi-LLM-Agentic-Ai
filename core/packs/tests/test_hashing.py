"""A pack's hash names its content: its files, and what `pack.yaml` says but its signatures."""

import hashlib
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from fource.packs import pack_sha256, read_folder

MANIFEST = "title: Exämple Sector\nid: example-sector\n"
SIGNED = MANIFEST + 'signatures: {approver: {key: "a", signed_at: "2026-10-12T11:00:00Z"}}\n'
Write = Callable[[Path, Mapping[str, str | bytes]], Path]


def hash_of(root: Path) -> str:
    return pack_sha256(*read_folder(root))


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_a_known_pack_has_a_known_hash_in_any_file_order(tmp_path: Path, write_pack: Write) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST, "README.md": "a pack\n"})
    # `pack.yaml` counts as its content in canonical JSON, the other files as their bytes.
    content = '{"id":"example-sector","title":"Exämple Sector"}'
    lines = [f"{sha256(content)}  pack.yaml\n", f"{sha256('a pack\n')}  README.md\n"]
    assert sorted(lines) == lines  # the lines are sorted, not the paths: README.md comes last
    manifest, files = read_folder(root)
    assert pack_sha256(manifest, files) == sha256("".join(sorted(lines)))
    assert pack_sha256(manifest, reversed(files)) == sha256("".join(sorted(lines)))


@pytest.mark.parametrize(
    ("name", "content", "changes"),
    [
        ("README.md", "read mf", True),
        ("pack.yaml", MANIFEST.replace("Sector", "Branch"), True),
        ("pack.yaml", "# a comment\n" + MANIFEST, False),
        ("pack.yaml", SIGNED, False),
    ],
    ids=["a byte of a file", "the title", "a comment", "a signature"],
)
def test_what_changes_the_hash(
    tmp_path: Path, write_pack: Write, name: str, content: str, changes: bool
) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST, "README.md": "read me"})
    before = hash_of(root)
    write_pack(root, {name: content})
    assert (hash_of(root) != before) is changes
