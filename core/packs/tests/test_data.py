"""Pack data is read strictly: nothing a parser would guess at, expand or fail on."""

import pytest

from fource.packs import MAX_DATA_BYTES, PackUnreadable, load_data

DEEP = "nested too deeply"


def short(value: object) -> str:
    """An id for a case: a long one doesn't fit in an environment variable on Windows."""
    return repr(value)[:24]


def refused(path: str, data: bytes) -> str:
    with pytest.raises(PackUnreadable) as caught:
        load_data(path, data)
    assert caught.value.code == "pack_unreadable"
    assert caught.value.message.startswith(f"{path}: ")
    return caught.value.message


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("a: &x [1]\nb: *x", "line 1: anchors and aliases"),
        ("a: *x", "undefined alias"),
        ("a: 1\na: 2", "line 2: duplicate key 'a'"),
        ("1: a", "a key must be text"),
        ("? !!str [a]\n: b", "a key must be text"),
        ("a: !!map [b]", "expected a mapping node"),
        ('a: "\\UFFFFFFFF"', "too large"),
        ("a: !!python/object:os.system [echo]", "constructor for the tag"),
        ("a: !thing 1", "constructor for the tag"),
        ("a: !!timestamp 2026-10-12", "constructor for the tag"),
        ("a: !!bool yes", "not true or false"),
        ("a: .nan", "not a finite number"),
        ("a: -.Inf", "not a finite number"),
        ("a: " + "9" * 5000, "4300 digits"),
        ("[" * 33 + "]" * 33, DEEP),
        ("{a: " * 33 + "1" + "}" * 33, DEEP),
        ("[" * 200_000, DEEP),
        ("a: 1\n---\nb: 2", "found another document"),
    ],
    ids=short,
)
def test_hostile_yaml_is_refused(text: str, says: str) -> None:
    assert says in refused("pack.yaml", text.encode())


def test_yaml_that_is_not_utf_8_is_refused() -> None:
    assert "is not UTF-8" in refused("pack.yaml", b"a: \xff")


@pytest.mark.parametrize(
    ("data", "says"),
    [
        (b'{"a": 1, "a": 2}', "duplicate key 'a'"),
        (b"[NaN]", "not a finite number"),
        (b"[-Infinity]", "not a finite number"),
        (b"[1e999]", "not a finite number"),
        (b"[" * 33 + b"]" * 33, DEEP),
        (b'{"a": ' * 33 + b"1" + b"}" * 33, DEEP),
        (b"[" * 200_000 + b"]" * 200_000, DEEP),
        (b"{", "line 1"),
        (b'"\xff"', "not UTF-8"),
    ],
    ids=short,
)
def test_hostile_json_is_refused(data: bytes, says: str) -> None:
    assert says in refused("rules.json", data)


def test_a_file_of_1_mib_loads_and_one_byte_more_is_refused() -> None:
    largest = b"a: " + b"x" * (MAX_DATA_BYTES - 3)
    assert MAX_DATA_BYTES == 1024 * 1024 == len(largest)
    assert load_data("pack.yaml", largest)
    assert "larger than 1 MiB" in refused("pack.yaml", largest + b"x")


@pytest.mark.parametrize("path", ["README.md", "x.JSON", "pack"])
def test_a_file_that_is_not_yaml_or_json_is_refused(path: str) -> None:
    # Read as YAML, a file named x.JSON would get past JSON's refusal of NaN.
    assert "is not a .yaml, .yml or .json file" in refused(path, b'{"a": NaN}')


@pytest.mark.parametrize("path", ["pack.yaml", "rules.json"])
def test_a_leading_byte_order_mark_is_ignored(path: str) -> None:
    assert load_data(path, b'\xef\xbb\xbf{"a": 1}') == {"a": 1}


@pytest.mark.parametrize("path", ["pack.yaml", "pack.yml", "rules.json"])
def test_32_levels_load(path: str) -> None:
    assert load_data(path, b"[" * 32 + b"]" * 32)


def test_plain_scalars_resolve_as_in_yaml_1_2() -> None:
    text = b"[no, yes, on, off, 1:30, 1_000, 0x1F, 0o17, 2026-10-12, 2026-10-12T10:00:00Z]"
    assert load_data("pack.yaml", text) == text.decode().strip("[]").split(", ")
    typed = load_data("pack.yaml", b"[0755, -3, true, False, TRUE, ~, null, 1.5e3, {<<: }]")
    # repr, because 1 == True and 1500 == 1500.0
    assert repr(typed) == repr([755, -3, True, False, True, None, None, 1500.0, {"<<": None}])


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("pack.yaml", rb'a: "\uD800"'),
        ("pack.yaml", rb'"\uD800": a'),
        ("pack.yaml", rb'a: "\uD83D\uDE00"'),
        ("rules.json", rb'{"a": "\ud800"}'),
        ("rules.json", b'"\xed\xa0\x80"'),
    ],
)
def test_a_lone_surrogate_is_refused(path: str, data: bytes) -> None:
    message = refused(path, data)
    assert "holds a lone surrogate" in message
    assert r"\U0001F600" in message


@pytest.mark.parametrize(
    ("path", "data"), [("pack.yaml", rb'"\U0001F600"'), ("rules.json", rb'"\ud83d\ude00"')]
)
def test_a_character_past_the_basic_plane_loads_as_one(path: str, data: bytes) -> None:
    assert load_data(path, data) == "\U0001f600"
