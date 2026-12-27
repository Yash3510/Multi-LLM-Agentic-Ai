"""A version is three numbers, and a range says which versions a dependency may be at."""

import pytest

from fource.packs import Version, parse_range


def test_versions_are_ordered_by_number_not_as_text() -> None:
    assert Version.parse("0.9.0") < Version.parse("0.10.0") < Version.parse("1.0.0")


@pytest.mark.parametrize(
    ("text", "inside", "outside"),
    [
        (">=0.2.0", ("0.2.0", "1.0.0"), ("0.1.9",)),
        (">0.2.0", ("0.2.1",), ("0.2.0",)),
        ("<=0.2.0", ("0.2.0",), ("0.2.1",)),
        ("<0.2.0", ("0.1.9",), ("0.2.0",)),
        ("==0.2.0", ("0.2.0",), ("0.2.1",)),
        ("1", ("1.0.0",), ("1.0.1", "0.9.0")),
        (">=0.2 <1.0", ("0.2.0", "0.9.9"), ("0.1.9", "1.0.0")),
        (" >=0.2   <1.0 ", ("0.2.0",), ("1.0.0",)),
    ],
)
def test_a_range_accepts_what_meets_every_comparator(
    text: str, inside: tuple[str, ...], outside: tuple[str, ...]
) -> None:
    wanted = parse_range(text)
    assert all(wanted.accepts(Version.parse(version)) for version in inside)
    assert not any(wanted.accepts(Version.parse(version)) for version in outside)


@pytest.mark.parametrize(
    "text",
    ["", " ", "~1.0", "=1.0", ">=", ">= 1.0", "1.0,<2", "1.0.0.0", "v1"]
    # Only a space separates comparators: not a tab, a line break or a no-break space.
    + [">=0.2\t<1.0", ">=0.2\n<1.0", ">=1\n", "\u00a0>=1"],
)
def test_what_is_not_a_range_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        parse_range(text)
