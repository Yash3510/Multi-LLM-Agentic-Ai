"""Checks a pack against the published schemas, then what they can't say. Every problem a step
finds is listed, not only the first, so an author can fix them together."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from jsonschema import Draft202012Validator, FormatChecker, ValidationError, validators
from jsonschema.protocols import Validator

from fource.identity import Role
from fource.packs.data import DATA_ENDINGS, load_data
from fource.packs.errors import PackInvalid
from fource.packs.hashing import pack_sha256
from fource.packs.reading import Caps, PackFile, read_folder
from fource.packs.schemas import schema
from fource.packs.versions import parse_range

_CAPS = Caps()
# As long as the database columns these are to be stored in; the schema sets no length.
_LONGEST = {"id": 64, "version": 32}

FORMATS = FormatChecker()


@FORMATS.checks("date-time", raises=ValueError)
def _is_date_time(value: object) -> bool:
    """jsonschema only checks date-time with an extra package; Python parses ISO 8601 itself."""
    if isinstance(value, str):
        if "T" not in value:
            raise ValueError(f"{value!r} has no time")
        datetime.fromisoformat(value)
    return True


def _pattern(
    validator: Validator, pattern: str, instance: Any, schema: Mapping[str, Any]
) -> Iterator[ValidationError]:
    """JSON Schema's `$` is the end of the text; Python's also matches before a last line break.
    Every published pattern ends with `$`, and none lets a line break end what it matches."""
    if isinstance(instance, str) and instance.endswith("\n"):
        yield ValidationError(f"{instance!r} does not match {pattern!r}")
    else:
        yield from Draft202012Validator.VALIDATORS["pattern"](validator, pattern, instance, schema)


# The stubs don't type `extend`.
_Checked = cast(
    "type[Draft202012Validator]",
    cast("Any", validators).extend(Draft202012Validator, {"pattern": _pattern}),
)


@dataclass(frozen=True)
class LoadedPack:
    """A pack read from its folder that passed the checks."""

    manifest: dict[str, object]
    rule_packs: tuple[dict[str, object], ...]
    files: tuple[PackFile, ...]
    sha256: str


def manifest_problems(manifest: object) -> list[str]:
    """What is wrong with what a `pack.yaml` says, each as `<where>: <problem>`."""
    # The other checks wait for the schema to pass, so they never meet a wrong type.
    problems = _schema_problems("pack", manifest, "manifest")
    return problems or _beyond_the_schema(cast("dict[str, Any]", manifest))


def load_pack(root: Path, caps: Caps = _CAPS) -> LoadedPack:
    """Reads and checks a pack folder. A file that can't be read safely is `PackUnreadable`;
    everything the checks refuse is one `PackInvalid`."""
    manifest, files = read_folder(root, caps)
    problems = [f"pack.yaml: {problem}" for problem in manifest_problems(manifest)]
    rule_packs: list[dict[str, object]] = []
    by_path = {file.path: file.data for file in files}
    # Reading the folder has made sure that `contents` maps each kind to text.
    for path in rule_pack_paths(by_path, cast("dict[str, str]", manifest.get("contents", {}))):
        rules = load_data(path, by_path[path])
        found = _schema_problems("rule-pack", rules, "rule pack")
        problems += [f"{path}: {problem}" for problem in found]
        rule_packs.append(cast("dict[str, object]", rules))  # or the pack is refused below
    if problems:
        raise PackInvalid(problems)
    return LoadedPack(manifest, tuple(rule_packs), files, pack_sha256(manifest, files))


def rule_pack_paths(paths: Iterable[str], contents: Mapping[str, str]) -> list[str]:
    """The rule pack files among `paths`: the data files directly in the folder `contents`
    names for the rules, in path order, which is the order `LoadedPack` keeps them in."""
    if "rules" not in contents:
        return []
    folder = contents["rules"].removesuffix("/") + "/"
    return sorted(
        path
        for path in paths
        if path.startswith(folder)
        and "/" not in path.removeprefix(folder)
        and path.endswith(DATA_ENDINGS)
    )


def _beyond_the_schema(manifest: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if manifest.get("code"):
        problems.append(
            "code: This pack carries code, which can't run until signing and the sandbox are "
            "built (WP-PK-03, WP-SB-01)."
        )
    for key, longest in _LONGEST.items():
        if len(manifest[key]) > longest:
            problems.append(f"{key}: is longer than {longest} characters")
    for index, role in enumerate(manifest.get("roles", [])):
        if role["core_role"] not in tuple(Role):
            problems.append(
                f"roles/{index}/core_role: {role['core_role']!r} is not a core role: "
                f"{', '.join(Role)}"
            )
    for key in ("subjects", "roles"):
        seen: set[str] = set()
        for index, item in enumerate(manifest.get(key, [])):
            if item["id"] in seen:
                problems.append(f"{key}/{index}/id: {item['id']!r} is used twice")
            seen.add(item["id"])
    for index, needed in enumerate(manifest.get("depends", [])):
        if needed["id"] == manifest["id"]:
            problems.append(f"depends/{index}/id: a pack can't depend on itself")
        try:
            parse_range(needed["version"])
        except ValueError:
            problems.append(
                f"depends/{index}/version: {needed['version']!r} is not a version range "
                'such as ">=0.2 <1.0"'
            )
    folders: dict[str, str] = {}
    for kind, folder in manifest.get("contents", {}).items():
        first = folders.setdefault(folder, kind)
        if first != kind:
            problems.append(f"contents/{kind}: names the same folder as {first}")
    return problems


def _validator(name: str) -> Validator:
    return _Checked(schema(name), format_checker=FORMATS)


def _schema_problems(name: str, document: Any, top: str) -> list[str]:
    return [
        f"{'/'.join(map(str, error.absolute_path)) or top}: {error.message}"
        for found in _validator(name).iter_errors(document)
        for error in _of_the_named_type(found)
    ]


def _of_the_named_type(error: ValidationError) -> list[ValidationError]:
    """For a rule, `oneOf` says only that it matches none of the types, with the whole rule
    printed out. Where one of them accepts the `type` the rule gives, that one's problems are
    the ones to report. Any other error is reported as it is."""
    inside = error.context or []
    others = {
        e.relative_schema_path[0]
        for e in inside
        if list(e.relative_path) == ["type"] and e.validator in ("const", "enum")
    }
    named = [e for e in inside if e.relative_schema_path[0] not in others]
    one_type = bool(others) and len({e.relative_schema_path[0] for e in named}) == 1
    return named if one_type else [error]
