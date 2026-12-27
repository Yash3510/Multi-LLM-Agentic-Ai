"""Reads a pack folder from the server's disk. The folder comes from outside, so every name
and type in it is checked before a file is taken."""

import hashlib
import os
import re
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


@dataclass(frozen=True)
class PackFile:
    """One file of a pack as it was read; `path` is inside the pack, with `/`."""

    path: str
    data: bytes
    sha256: str


def read_folder(root: Path) -> tuple[dict[str, object], tuple[PackFile, ...]]:
    """What `pack.yaml` says, and every file of the pack in path order."""
    top = root.resolve()
    if not top.is_dir():
        raise _refused(str(root), "is not a folder")
    if not os.path.lexists(top / _MANIFEST):
        raise _refused(_MANIFEST, "is missing")
    if (top / _MANIFEST).is_symlink() or not (top / _MANIFEST).is_file():
        raise _refused(_MANIFEST, "is not a plain file")
    manifest_data = (top / _MANIFEST).read_bytes()
    manifest = load_data(_MANIFEST, manifest_data)
    if not isinstance(manifest, dict):
        raise _refused(_MANIFEST, "is not a mapping")
    found = cast("dict[str, object]", manifest)
    folders, rules = _contents(found)
    files: list[PackFile] = []
    for path, disk in _walk(top, folders, rules):
        data = manifest_data if path == _MANIFEST else disk.read_bytes()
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


def _contents(manifest: dict[str, object]) -> tuple[set[str], str | None]:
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


def _walk(top: Path, folders: set[str], rules: str | None) -> Iterator[tuple[str, Path]]:
    """Every file under `top`, as its path in the pack and its path on disk."""
    waiting = [top]
    while waiting:
        folder = waiting.pop()
        with os.scandir(folder) as listing:
            entries = sorted(listing, key=lambda entry: entry.name)
        twin = case_twin(entry.name for entry in entries)
        if twin:
            raise _refused(twin, "differs only in case from another name in its folder")
        for entry in entries:
            disk = Path(entry.path)
            path = disk.relative_to(top).as_posix()
            if entry.is_symlink() or entry.is_junction():
                raise _refused(path, "is a link")
            if not _NAME.fullmatch(entry.name):
                raise _refused(
                    path, "is not a plain name: letters, digits, - and _, one ending in lower case"
                )
            if not disk.resolve().is_relative_to(top):
                raise _refused(path, "leads outside the pack")
            if entry.is_dir(follow_symlinks=False):
                if folder == top and entry.name not in folders:
                    raise _refused(path, "is a folder that `contents` in pack.yaml does not name")
                if rules and path.startswith(f"{rules}/"):
                    raise _refused(path, "the rules folder holds no folders")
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
                yield path, disk


def _refused(path: str, problem: str) -> PackUnreadable:
    return PackUnreadable([f"{path}: {problem}"])
