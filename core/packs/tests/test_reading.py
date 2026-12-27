"""A pack folder comes from outside: only plain files of the listed kinds are read from it."""

import hashlib
import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from fource.packs import PackUnreadable, read_folder
from fource.packs.reading import case_twin

MANIFEST = "id: example-sector\ncontents:\n  rules: rules/\n  demo: demo/\n"
Write = Callable[[Path, Mapping[str, str | bytes]], Path]


def refused(root: Path) -> str:
    with pytest.raises(PackUnreadable) as caught:
        read_folder(root)
    return caught.value.message


def test_the_top_files_and_listed_folders_are_read(tmp_path: Path, write_pack: Write) -> None:
    files = {
        "pack.yaml": MANIFEST,
        "README.md": "read me",
        "CHANGELOG.md": "changes",
        "AGENTS.md": "notes",
        "demo/nested/sheet.csv": "a,b",
    }
    manifest, read = read_folder(write_pack(tmp_path, files))
    assert manifest["id"] == "example-sector"
    expected = sorted((name, text.encode()) for name, text in files.items())
    assert [(file.path, file.data) for file in read] == expected
    assert all(file.sha256 == hashlib.sha256(file.data).hexdigest() for file in read)


def test_a_listed_folder_may_be_missing(tmp_path: Path, write_pack: Write) -> None:
    _, read = read_folder(write_pack(tmp_path, {"pack.yaml": MANIFEST}))
    assert [file.path for file in read] == ["pack.yaml"]


@pytest.mark.parametrize(
    ("name", "says"),
    [
        ("extra/notes.md", "extra: is a folder that `contents` in pack.yaml does not name"),
        ("notes.md", "notes.md: only pack.yaml, README.md, CHANGELOG.md and AGENTS.md"),
        ("rules/old/a.yaml", "rules/old: the rules folder holds no folders"),
        ("demo/.hidden.md", "demo/.hidden.md: is not a plain name"),
        ("demo/my notes.md", "demo/my notes.md: is not a plain name"),
        ("demo/notes.v2.md", "demo/notes.v2.md: is not a plain name"),
        ("demo/notes.MD", "demo/notes.MD: is not a plain name"),
        ("demo/run.py", "demo/run.py: is not a file type a pack may hold"),
        ("demo/run.sh", "demo/run.sh: is not a file type a pack may hold"),
        ("demo/run.exe", "demo/run.exe: is not a file type a pack may hold"),
        ("demo/run", "demo/run: is not a file type a pack may hold"),
    ],
)
def test_what_a_pack_may_not_hold_is_refused(
    tmp_path: Path, write_pack: Write, name: str, says: str
) -> None:
    assert says in refused(write_pack(tmp_path, {"pack.yaml": MANIFEST, name: ""}))


def test_the_rules_folder_is_the_one_contents_names(tmp_path: Path, write_pack: Write) -> None:
    files = {"pack.yaml": "contents: {rules: my-rules/}", "my-rules/a.yaml": "a: 1"}
    _, read = read_folder(write_pack(tmp_path, files))
    assert [file.path for file in read] == ["my-rules/a.yaml", "pack.yaml"]
    write_pack(tmp_path, {"my-rules/old/a.yaml": "a: 1"})
    assert "my-rules/old: the rules folder holds no folders" in refused(tmp_path)


def test_a_name_that_ends_in_a_dot_is_refused(tmp_path: Path, write_pack: Write) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST, "demo/a.md": ""}).resolve()
    name = str(root / "demo" / "notes.")
    # Windows drops a trailing dot unless the path is given in its long form.
    disk = f"\\\\?\\{name}" if sys.platform == "win32" else name
    Path(disk).write_bytes(b"")
    try:
        assert "demo/notes.: is not a plain name" in refused(root)
    finally:
        os.remove(disk)


def test_names_that_differ_only_in_case_are_refused(
    tmp_path: Path, write_pack: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST, "demo/a.md": ""})
    assert case_twin(["a.md", "b.md", "A.md"]) == "A.md"
    assert case_twin(["a.md", "b.md"]) is None
    if (root / "demo" / "A.md").exists():  # this file system can't hold both

        def found(names: object) -> str:
            return "a.md"

        monkeypatch.setattr("fource.packs.reading.case_twin", found)
    else:
        (root / "demo" / "A.md").write_bytes(b"")
    assert "differs only in case" in refused(root)


def test_a_link_is_refused(tmp_path: Path, write_pack: Write) -> None:
    outside = write_pack(tmp_path / "outside", {"secret.md": "not the pack's"})
    inner = write_pack(tmp_path / "inner", {"pack.yaml": MANIFEST, "demo/a.md": ""})
    top = write_pack(tmp_path / "top", {"README.md": ""})
    if sys.platform == "win32":  # a junction needs no privilege, a symlink may
        import _winapi

        _winapi.CreateJunction(str(outside), str(inner / "demo" / "linked"))
        _winapi.CreateJunction(str(outside), str(top / "pack.yaml"))
    else:
        (inner / "demo" / "linked").symlink_to(outside / "secret.md")
        (top / "pack.yaml").symlink_to(outside / "secret.md")
    assert "demo/linked: is a link" in refused(inner)
    assert "pack.yaml: is not a plain file" in refused(top)


def test_a_folder_without_pack_yaml_and_a_file_as_the_root_are_refused(
    tmp_path: Path, write_pack: Write
) -> None:
    root = write_pack(tmp_path, {"README.md": ""})
    assert "pack.yaml: is missing" in refused(root)
    assert "is not a folder" in refused(root / "README.md")


@pytest.mark.parametrize(
    ("manifest", "says"),
    [
        ("[a]", "pack.yaml: is not a mapping"),
        ("contents: [rules/]", "pack.yaml: `contents` must name a folder"),
        ("contents: {rules: 1}", "pack.yaml: `contents` must name a folder"),
    ],
)
def test_contents_must_name_folders(
    tmp_path: Path, write_pack: Write, manifest: str, says: str
) -> None:
    assert says in refused(write_pack(tmp_path, {"pack.yaml": manifest}))
