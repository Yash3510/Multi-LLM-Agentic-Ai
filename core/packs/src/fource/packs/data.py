"""One strict reader for a pack's YAML and JSON. A pack comes from outside, so anything a
parser would guess at, expand or fail on is refused."""

import json
import math
import re
from collections.abc import Hashable
from typing import Any, cast

import yaml

from fource.packs.errors import PackUnreadable

DATA_ENDINGS = (".yaml", ".yml", ".json")
MAX_DATA_BYTES = 1024 * 1024
MAX_DEPTH = 32
_TOO_DEEP = "nested too deeply"
_YAML = "tag:yaml.org,2002:"
_SURROGATE = re.compile(r"[\ud800-\udfff]")
# PyYAML doesn't join an escaped pair, so the advice is the character or one long escape.
_LONE = 'holds a lone surrogate: write the character itself, or an escape such as "\\U0001F600"'
# YAML 1.2's core scalars without its octal and hex, with the characters each can start with.
# PyYAML's own are YAML 1.1's, where yes and 1:30 are not text and a date is not a string.
_SCALARS = (
    ("null", r"~|null|Null|NULL|", ["~", "n", "N", ""]),
    ("bool", r"true|True|TRUE|false|False|FALSE", list("tTfF")),
    ("int", r"[-+]?[0-9]+", list("-+0123456789")),
    (
        "float",
        r"[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?|[-+]?\.(inf|Inf|INF)|\.(nan|NaN|NAN)",
        list("-+.0123456789"),
    ),
)


def load_data(path: str, data: bytes) -> object:
    """What a `.yaml`, `.yml` or `.json` file of a pack says. `path` names it in a refusal."""
    if not path.endswith(DATA_ENDINGS):
        raise _refused(path, "is not a .yaml, .yml or .json file")
    if len(data) > MAX_DATA_BYTES:
        raise _refused(path, "is larger than 1 MiB")
    try:
        if path.endswith(".json"):
            # surrogatepass lets raw surrogate bytes through, to be refused by name.
            result = json.loads(
                data.decode("utf-8-sig", "surrogatepass"),  # -sig: YAML skips a BOM too
                object_pairs_hook=_object,
                parse_float=_finite,
                parse_constant=_finite,
            )
        else:
            result = yaml.load(data.decode("utf-8"), Loader=_StrictLoader)
    except RecursionError:
        raise _refused(path, _TOO_DEEP) from None
    except UnicodeDecodeError:
        raise _refused(path, "is not UTF-8") from None
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark
        where = f"line {mark.line + 1}: " if mark else ""
        raise _refused(path, f"{where}{error.problem}") from None
    # OverflowError: an escape past the last character, such as "\\UFFFFFFFF".
    except (yaml.YAMLError, ValueError, OverflowError) as error:
        raise _refused(path, " ".join(str(error).split())) from None
    _check(path, result)
    return result


def _check(path: str, result: object) -> None:
    """Refuses nesting over `MAX_DEPTH` and a lone surrogate in any key or value, which the
    pack's hash couldn't encode. It keeps its own list, so depth can't overflow the stack."""
    left: list[tuple[object, int]] = [(result, 1)]
    while left:
        item, level = left.pop()
        if isinstance(item, str):
            if _SURROGATE.search(item):
                raise _refused(path, _LONE)
        elif isinstance(item, dict | list):
            if level > MAX_DEPTH:
                raise _refused(path, _TOO_DEEP)
            if isinstance(item, dict):
                found = cast("dict[object, object]", item)
                inside = [*found, *found.values()]
            else:
                inside = cast("list[object]", item)
            left.extend((child, level + 1) for child in inside)


def _refused(path: str, problem: str) -> PackUnreadable:
    return PackUnreadable([f"{path}: {problem}"])


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    found: dict[str, object] = {}
    for key, value in pairs:
        if key in found:
            raise ValueError(f"duplicate key {key!r}")
        found[key] = value
    return found


def _finite(text: str) -> float:
    value = float(text.lower().replace(".inf", "inf").replace(".nan", "nan"))
    if not math.isfinite(value):
        raise ValueError(f"{text} is not a finite number")
    return value


def _at(mark: yaml.Mark | None, problem: str) -> yaml.MarkedYAMLError:
    return yaml.MarkedYAMLError(problem=problem, problem_mark=mark)


def _bool(loader: yaml.SafeLoader, node: yaml.ScalarNode) -> bool:
    text = loader.construct_scalar(node)
    if text not in ("true", "True", "TRUE", "false", "False", "FALSE"):
        raise _at(node.start_mark, f"{text!r} is not true or false")
    return text.lower() == "true"


def _int(loader: yaml.SafeLoader, node: yaml.ScalarNode) -> int:
    return int(loader.construct_scalar(node))  # decimal only: 0755 is 755, not octal


def _float(loader: yaml.SafeLoader, node: yaml.ScalarNode) -> float:
    return _finite(loader.construct_scalar(node))


# The pure-Python loader: a C loader's composer can't be overridden.
class _StrictLoader(yaml.SafeLoader):
    yaml_implicit_resolvers = {
        first: [
            (_YAML + tag, re.compile(rf"^(?:{pattern})$"))
            for tag, pattern, firsts in _SCALARS
            if first in firsts
        ]
        for first in {first for _, _, firsts in _SCALARS for first in firsts}
    }
    # Only these are built. None stands for every other tag, and refuses it.
    yaml_constructors: dict[str | None, Any] = {
        **{
            tag: yaml.SafeLoader.yaml_constructors[tag]
            for tag in (None, _YAML + "null", _YAML + "str", _YAML + "seq", _YAML + "map")
        },
        _YAML + "bool": _bool,
        _YAML + "int": _int,
        _YAML + "float": _float,
    }

    def compose_node(self, parent: yaml.Node | None, index: int) -> yaml.Node | None:
        node = super().compose_node(parent, index)
        # An alias needs an anchor before it, so refusing anchors stops expansion.
        if node is not None and self.anchors:
            raise _at(node.start_mark, "anchors and aliases are not allowed")
        return node

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen: set[str] = set()
        # `!!map` can put this on any node; what isn't a mapping is left for PyYAML to refuse.
        pairs: list[tuple[yaml.Node, yaml.Node]] = node.value if node.id == "mapping" else []
        for key, _ in pairs:
            if not isinstance(key, yaml.ScalarNode) or key.tag != _YAML + "str":
                raise _at(key.start_mark, "a key must be text")
            if key.value in seen:
                raise _at(key.start_mark, f"duplicate key {key.value!r}")
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)
