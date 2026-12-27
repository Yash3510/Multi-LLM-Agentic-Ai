"""Checks a pack against the published schemas, then what they can't say. Every problem a step
finds is listed, not only the first, so an author can fix them together."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from typing import Any, cast

from jsonschema import Draft202012Validator, FormatChecker, ValidationError, validators
from jsonschema.protocols import Validator

from fource.identity import Role
from fource.ledger import MAX_REF_LENGTH
from fource.packs.data import DATA_ENDINGS, load_data
from fource.packs.errors import PackInvalid
from fource.packs.hashing import pack_sha256
from fource.packs.ids import qualified
from fource.packs.reading import Caps, PackFile, read_folder
from fource.packs.schemas import schema
from fource.packs.versions import parse_range

_CAPS = Caps()
# As long as the database columns that hold them; the schema sets no length.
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

    @property
    def subjects(self) -> tuple[dict[str, object], ...]:
        """The manifest's subjects, each id namespaced."""
        return self._namespaced("subjects")

    @property
    def roles(self) -> tuple[dict[str, object], ...]:
        """The manifest's roles, each id namespaced."""
        return self._namespaced("roles")

    def _namespaced(self, key: str) -> tuple[dict[str, object], ...]:
        pack_id = cast("str", self.manifest["id"])
        declared = cast("list[dict[str, str]]", self.manifest.get(key, []))
        return tuple({**item, "id": qualified(pack_id, item["id"])} for item in declared)


def manifest_problems(manifest: object) -> list[str]:
    """What is wrong with what a `pack.yaml` says, each as `<where>: <problem>`."""
    # The other checks wait for the schema to pass, so they never meet a wrong type.
    problems = _schema_problems("pack", manifest, "manifest")
    return problems or _beyond_the_schema(cast("dict[str, Any]", manifest))


def load_pack(root: Path, caps: Caps = _CAPS) -> LoadedPack:
    """Reads and checks a pack folder. A file that can't be read safely is `PackUnreadable`;
    everything the checks refuse is one `PackInvalid`."""
    manifest, files = read_folder(root, caps)
    shape = _schema_problems("pack", manifest, "manifest")
    problems = [f"pack.yaml: {p}" for p in shape or _beyond_the_schema(manifest)]
    if not shape:  # the checks against the manifest wait for its schema, like its own
        problems += _folder_problems(root.resolve(), manifest)
    rule_packs: list[tuple[str, dict[str, Any]]] = []  # those that pass their schema
    by_path = {file.path: file.data for file in files}
    # Reading the folder has made sure that `contents` maps each kind to text.
    paths = rule_pack_paths(by_path, cast("dict[str, str]", manifest.get("contents", {})))
    for path in paths:
        rules = load_data(path, by_path[path])
        found = _schema_problems("rule-pack", rules, "rule pack")
        # What a rule pack says of itself is checked only once it has the schema's shape.
        inside = found or _inside_problems(cast("dict[str, Any]", rules))
        problems += [f"{path}: {problem}" for problem in inside]
        if not found:
            rule_packs.append((path, cast("dict[str, Any]", rules)))
    for path, data in by_path.items():
        # The other data files have no schema yet, but must still read as data.
        if path.endswith(DATA_ENDINGS) and path != "pack.yaml" and path not in paths:
            load_data(path, data)
    pack_id = None if shape else cast("str", manifest["id"])
    problems += _identity_problems(pack_id, rule_packs)
    if problems:
        raise PackInvalid(problems)
    checked = tuple(rules for _, rules in rule_packs)
    return LoadedPack(manifest, checked, files, pack_sha256(manifest, files))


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
        problems += _used_twice(key, manifest.get(key, []))
    # An install's ledger entry names each signature's key, so a key must fit in a ref.
    for role, block in manifest.get("signatures", {}).items():
        if not block["key"].isprintable() or len(block["key"]) > MAX_REF_LENGTH:
            problems.append(
                f"signatures/{role}/key: must be printable text of at most "
                f"{MAX_REF_LENGTH} characters"
            )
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


def _used_twice(key: str, items: list[dict[str, Any]]) -> list[str]:
    seen: set[str] = set()
    problems: list[str] = []
    for index, item in enumerate(items):
        if item["id"] in seen:
            problems.append(f"{key}/{index}/id: {item['id']!r} is used twice")
        seen.add(item["id"])
    return problems


def _inside_problems(rules: dict[str, Any]) -> list[str]:
    """Ids declared once and used as declared, and a date the calendar has."""
    declared = {parameter["id"] for parameter in rules["parameters"]}
    named = {rule["id"] for rule in rules["rules"]}
    problems = _used_twice("parameters", rules["parameters"])
    problems += _used_twice("rules", rules["rules"])
    for index, rule in enumerate(rules["rules"]):
        if rule["parameter"] not in declared:
            problems.append(
                f"rules/{index}/parameter: {rule['parameter']!r} is not a declared parameter"
            )
        if rule["type"] == "date" and rule["reference"] not in declared | {"run_date"}:
            problems.append(
                f"rules/{index}/reference: {rule['reference']!r} is not run_date "
                "or a declared parameter"
            )
    for index, test in enumerate(rules["tests"]):
        problems += [
            f"tests/{index}/readings: {name!r} is not a declared parameter"
            for name in test["readings"]
            if name not in declared
        ]
        problems += [
            f"tests/{index}/expect: {name!r} is not a rule of this rule pack"
            for name in test["expect"]
            if name not in named
        ]
    try:
        date.fromisoformat(rules["effective_from"])
    except ValueError:
        problems.append(f"effective_from: {rules['effective_from']!r} is not a date")
    return problems


def _folder_problems(top: Path, manifest: Mapping[str, object]) -> list[str]:
    """A folder at `packs/<kind>/<id>` is named as the repo check asks."""
    if top.parent.parent.name != "packs":
        return []
    return [
        f"pack.yaml: {key}: {manifest[key]!r} must match its folder {folder}"
        for key, folder in (("id", top.name), ("kind", top.parent.name))
        if manifest[key] != folder
    ]


def _identity_problems(
    pack_id: str | None, rule_packs: list[tuple[str, dict[str, Any]]]
) -> list[str]:
    """Each rule pack is in this pack's namespace, in the file named by its id, and alone
    under that id. `pack_id` is None when the manifest can't say what it is."""
    problems: list[str] = []
    seen: dict[str, str] = {}
    for path, rules in rule_packs:
        namespace, _, name = rules["pack"].partition("/")
        if pack_id and namespace != pack_id:
            problems.append(
                f"{path}: pack: {rules['pack']!r} is in another pack's namespace: "
                f"it must start with {pack_id}/"
            )
        if PurePosixPath(path).stem != name:
            problems.append(
                f"{path}: pack: the file of rule pack {name!r} must be named "
                f"{name}.yaml, .yml or .json"
            )
        first = seen.setdefault(name, path)
        if first != path:
            problems.append(f"{path}: pack: the rule pack id {name!r} is also in {first}")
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
