"""A pack folder comes from outside: only plain files of the listed kinds are read from it."""

import hashlib
import os
import sys
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

import pytest

from fource.packs import Caps, PackUnreadable, read_folder
from fource.packs.reading import case_twin, read_file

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

        def found(names: Iterable[str]) -> str | None:
            return "a.md" if "a.md" in names else None

        monkeypatch.setattr("fource.packs.reading.case_twin", found)
    else:
        (root / "demo" / "A.md").write_bytes(b"")
    assert "demo/a.md: differs only in case" in refused(root)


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


def test_a_file_swapped_after_the_walk_is_refused(tmp_path: Path) -> None:
    path, other = tmp_path / "a.md", tmp_path / "b.md"
    path.write_bytes(b"walked")
    walked = os.lstat(path)
    other.write_bytes(b"other")
    os.replace(other, path)
    with pytest.raises(PackUnreadable, match="a.md: changed while it was being read"):
        read_file(path, "a.md", walked, 100)


def test_a_file_over_its_cap_is_refused_from_the_bytes_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "a.md"
    path.write_bytes(b"x" * 11)
    fstat = os.fstat

    def smaller(descriptor: int) -> os.stat_result:
        found = fstat(descriptor)
        return os.stat_result((*found[:6], 10, *found[7:10]))  # the seventh is the size

    monkeypatch.setattr(os, "fstat", smaller)
    with pytest.raises(PackUnreadable, match="a.md: is larger than 10 bytes"):
        read_file(path, "a.md", os.lstat(path), 10)


def test_the_caps_are_the_designs() -> None:
    mib = 1024 * 1024
    assert Caps() == Caps(1000, 8 * mib, 32 * mib, 6, 200)


@pytest.mark.parametrize(
    ("caps", "says"),
    [
        (Caps(files=2), "holds more than 2 files"),
        (Caps(file_bytes=100), "demo/a/b.md: is larger than 100 bytes"),
        (Caps(pack_bytes=150), "makes the pack larger than 150 bytes"),
        (Caps(depth=1), "demo/a: is more than 1 folders deep"),
        (Caps(path_chars=10), "demo/a/b.md: its path is longer than 10 characters"),
    ],
)
def test_each_cap_is_enforced(tmp_path: Path, write_pack: Write, caps: Caps, says: str) -> None:
    files = {"pack.yaml": MANIFEST, "demo/a/b.md": "b" * 101, "demo/c.md": "c" * 60}
    root = write_pack(tmp_path, files)
    total = sum(map(len, files.values()))
    read_folder(root, Caps(3, 101, total, 2, 11))  # each cap exactly met
    with pytest.raises(PackUnreadable, match=says):
        read_folder(root, caps)


@pytest.mark.parametrize("name", ["pack.yaml", "demo/scan.png"])
def test_a_git_lfs_pointer_is_refused(tmp_path: Path, write_pack: Write, name: str) -> None:
    pointer = "version https://git-lfs.github.com/spec/v1\noid sha256:00\nsize 12\n"
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST, name: pointer})
    assert f"{name}: is a Git LFS pointer, not the file: run `git lfs pull`" in refused(root)


def test_a_file_the_system_will_not_give_is_refused(
    tmp_path: Path, write_pack: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST})

    def denied(path: str, flags: int) -> int:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(os, "open", denied)
    assert "pack.yaml: could not be read (Permission denied)" in refused(root)


def test_a_refusal_from_the_system_gives_the_path_in_the_pack(
    tmp_path: Path, write_pack: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST, "demo/deep/a.md": ""})
    opened = os.open

    def denied(path: str, flags: int) -> int:
        if Path(path).name == "a.md":
            raise PermissionError(13, "Permission denied", str(path))
        return opened(path, flags)

    monkeypatch.setattr(os, "open", denied)
    assert refused(root) == "demo/deep/a.md: could not be read (Permission denied)"


def test_a_folder_the_system_will_not_list_is_named_as_given(
    tmp_path: Path, write_pack: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST})

    def denied(path: Path) -> None:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(os, "scandir", denied)
    assert refused(root) == f"{root}: could not be read (Permission denied)"


def test_a_root_the_system_will_not_resolve_is_refused(
    tmp_path: Path, write_pack: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = write_pack(tmp_path, {"pack.yaml": MANIFEST})

    def failed(self: Path, strict: bool = False) -> Path:
        raise OSError(5, "Input/output error", str(self))

    monkeypatch.setattr(Path, "resolve", failed)
    assert refused(root) == f"{root}: could not be read (Input/output error)"
