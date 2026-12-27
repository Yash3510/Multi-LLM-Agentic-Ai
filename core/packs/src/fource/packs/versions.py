"""Pack versions and the ranges a dependency names: up to three numbers, and comparators that
must all hold, such as `>=0.2 <1.0`. PEP 440 writes its ranges with commas, so this is its own."""

import operator
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

_NUMBERS = re.compile(r"[0-9]+(\.[0-9]+){0,2}")


class Version(NamedTuple):
    """Ordered by its numbers, so 0.10.0 comes after 0.9.0."""

    major: int
    minor: int = 0
    patch: int = 0

    @classmethod
    def parse(cls, text: str) -> "Version":
        """One to three numbers with dots between; a part left out is 0."""
        if not _NUMBERS.fullmatch(text):
            raise ValueError(f"{text!r} is not a version")
        return cls(*map(int, text.split(".")))


# A bare version means `==`.
_OPERATORS: dict[str, Callable[[Version, Version], bool]] = {
    "": operator.eq,
    "==": operator.eq,
    ">=": operator.ge,
    ">": operator.gt,
    "<=": operator.le,
    "<": operator.lt,
}


@dataclass(frozen=True)
class Range:
    """The comparators of a range, each a sign and the version beside it."""

    comparators: tuple[tuple[str, Version], ...]

    def accepts(self, version: Version) -> bool:
        return all(_OPERATORS[sign](version, bound) for sign, bound in self.comparators)


def parse_range(text: str) -> Range:
    """A range as written, comparators with spaces between; `ValueError` if it isn't one."""
    comparators: list[tuple[str, Version]] = []
    # Split on the space alone: a tab or a line break stays in its part, which then is refused.
    for part in filter(None, text.split(" ")):
        bound = part.lstrip("<>=")
        sign = part.removesuffix(bound)
        if sign not in _OPERATORS:
            raise ValueError(f"{part!r} is not a comparator")
        comparators.append((sign, Version.parse(bound)))
    if not comparators:
        raise ValueError("a range names a version")
    return Range(tuple(comparators))
