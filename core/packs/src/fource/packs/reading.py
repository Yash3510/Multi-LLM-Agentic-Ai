"""Reads a pack folder from the server's disk. The folder comes from outside, so every name,
type and size in it is checked, and each file is read once: that copy is what is hashed,
parsed and stored."""

import hashlib
import os
import re
import stat
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from fource.packs.data import load_data
from fource.packs.errors import PackUnreadable

_MANIFEST = "pack.yaml"
_TOP_FILES = (_MANIFEST, "README.md", "CHANGELOG.md", "AGENTS.md")
# No hidden file, no space, no `..`, and one ending at most, in lower case.
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(\.[a-z0-9]+)?")
# No script: these are data, documents and pictures.
_TYPES = frozenset(".yaml .yml .json .md .txt .csv .pdf .png .jpg .jpeg .docx .xlsx .pptx".split())
# Where the system has them: no newline translation, no following a link, and no waiting on a
# pipe put where a file was.
_FLAGS = getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
_LFS_POINTER = b"version https://git-lfs.github.com/spec/v1"


@dataclass(frozen=True)
class Caps:
    """The most a pack folder may hold; `depth` counts folders, `path_chars` a path inside
    the pack."""

    files: int = 1000
    file_bytes: int = 8 * 1024 * 1024
    pack_bytes: int = 32 * 1024 * 1024
    depth: int = 6
    path_chars: int = 200


_CAPS = Caps()


@dataclass(frozen=True)
class PackFile:
    """One file of a pack as it was read; `path` is inside the pack, with `/`."""

    path: str
    data: bytes
    sha256: str


def read_folder(root: Path, caps: Caps = _CAPS) -> tuple[dict[str, object], tuple[PackFile, ...]]:
    """What `pack.yaml` says, and every file of the pack in path order."""
    top = root
    try:
        top = root.resolve()
        return _read_folder(root, top, caps)
    except OSError as error:
        where = _inside(error.filename, root, top)
        raise _refused(where, f"could not be read ({error.strerror})") from None


def read_file(disk: Path, path: str, walked: os.stat_result, cap: int) -> bytes:
    """The bytes of the file that was checked as `walked`, at most `cap` of them. What is
    open is compared with it, since the name may stand for something else by now."""
    descriptor = os.open(disk, os.O_RDONLY | _FLAGS)
    with os.fdopen(descriptor, "rb") as handle:
        found = os.fstat(descriptor)
        same = (found.st_dev, found.st_ino) == (walked.st_dev, walked.st_ino)
        if not same or not stat.S_ISREG(found.st_mode):
            raise _refused(path, "changed while it was being read")
        # One byte past the cap tells a file that grew.
        data = handle.read(cap + 1) if found.st_size <= cap else None
    if data is None or len(data) > cap:
        raise _refused(path, f"is larger than {cap} bytes")
    return data


def _inside(filename: str | None, root: Path, top: Path) -> str:
    """The path inside the pack of what the system refused, else the folder as it was given."""
    if filename and Path(filename) != top and Path(filename).is_relative_to(top):
        return Path(filename).relative_to(top).as_posix()
    return str(root)


def _take(disk: Path, path: str, walked: os.stat_result, caps: Caps) -> bytes:
    data = read_file(disk, path, walked, caps.file_bytes)
    if data.startswith(_LFS_POINTER):
        raise _refused(path, "is a Git LFS pointer, not the file: run `git lfs pull`")
    return data


def _read_folder(
    root: Path, top: Path, caps: Caps
) -> tuple[dict[str, object], tuple[PackFile, ...]]:
    if not top.is_dir():
        raise _refused(str(root), "is not a folder")
    try:
        walked = os.lstat(top / _MANIFEST)
    except FileNotFoundError:
        raise _refused(_MANIFEST, "is missing") from None
    if not stat.S_ISREG(walked.st_mode):
        raise _refused(_MANIFEST, "is not a plain file")
    manifest_data = _take(top / _MANIFEST, _MANIFEST, walked, caps)
    manifest = load_data(_MANIFEST, manifest_data)
    if not isinstance(manifest, dict):
        raise _refused(_MANIFEST, "is not a mapping")
    found = cast("dict[str, object]", manifest)
    folders, rules = contents_folders(found)
    files: list[PackFile] = []
    size = 0
    for path, disk, walked in _walk(top, folders, rules, caps):
        if len(files) == caps.files:
            raise _refused(path, f"the pack holds more than {caps.files} files")
        data = manifest_data if path == _MANIFEST else _take(disk, path, walked, caps)
        size += len(data)
        if size > caps.pack_bytes:
            raise _refused(path, f"makes the pack larger than {caps.pack_bytes} bytes")
        files.append(PackFile(path, data, hashlib.sha256(data).hexdigest()))
    return found, tuple(sorted(files, key=lambda file: file.path))


def case_twin(names: Iterable[str]) -> str | None:
    """A name that differs from an earlier one only in case."""
    seen: set[str] = set()
    for name in names:
        if name.casefold() in seen:
            return name
        seen.add(name.casefold())
    return None


def contents_folders(manifest: dict[str, object]) -> tuple[set[str], str | None]:
    """The folders `contents` names, and which of them holds the rules. The schema isn't
    checked yet: a name no folder has lets nothing in."""
    contents = manifest.get("contents", {})
    if isinstance(contents, dict):
        named = cast("dict[str, object]", contents)
        folders = {
            kind: value.removesuffix("/") for kind, value in named.items() if isinstance(value, str)
        }
        if len(folders) == len(named):
            return set(folders.values()), folders.get("rules")
    raise _refused(_MANIFEST, "`contents` must name a folder for each kind")


def _walk(
    top: Path, folders: set[str], rules: str | None, caps: Caps
) -> Iterator[tuple[str, Path, os.stat_result]]:
    """Every file under `top`: its path in the pack, its path on disk and its `lstat`."""
    waiting = [top]
    while waiting:
        folder = waiting.pop()
        with os.scandir(folder) as listing:
            entries = sorted(listing, key=lambda entry: entry.name)
        twin = case_twin(entry.name for entry in entries)
        if twin:
            path = (folder / twin).relative_to(top).as_posix()
            raise _refused(path, "differs only in case from another name in its folder")
        for entry in entries:
            disk = Path(entry.path)
            path = disk.relative_to(top).as_posix()
            if entry.is_symlink() or entry.is_junction():
                raise _refused(path, "is a link")
            if not _NAME.fullmatch(entry.name):
                raise _refused(
                    path, "is not a plain name: letters, digits, - and _, one ending in lower case"
                )
            if len(path) > caps.path_chars:
                raise _refused(path, f"its path is longer than {caps.path_chars} characters")
            if not disk.resolve().is_relative_to(top):
                raise _refused(path, "leads outside the pack")
            if entry.is_dir(follow_symlinks=False):
                if folder == top and entry.name not in folders:
                    raise _refused(path, "is a folder that `contents` in pack.yaml does not name")
                if rules and path.startswith(f"{rules}/"):
                    raise _refused(path, "the rules folder holds no folders")
                if len(path.split("/")) > caps.depth:
                    raise _refused(path, f"is more than {caps.depth} folders deep")
                waiting.append(disk)
            elif not entry.is_file(follow_symlinks=False):
                raise _refused(path, "is not a plain file or folder")
            elif folder == top and entry.name not in _TOP_FILES:
                raise _refused(
                    path, "only pack.yaml, README.md, CHANGELOG.md and AGENTS.md may sit at the top"
                )
            elif disk.suffix not in _TYPES:
                raise _refused(path, "is not a file type a pack may hold")
            else:
                yield path, disk, os.lstat(disk)


def _refused(path: str, problem: str) -> PackUnreadable:
    return PackUnreadable([f"{path}: {problem}"])
