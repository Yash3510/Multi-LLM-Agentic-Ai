import re
import uuid

import pytest

from fource.identity import setup_code, setup_code_matches

SECRET = "s" * 40
ORG = uuid.UUID("0192f5a0-0000-7000-8000-000000000003")
# The first 80 bits of HMAC-SHA256 over str(ORG), under a key that is itself the HMAC-SHA256
# of SECRET over b"4ce-setup-code-v1", in Crockford's base32; computed once with the standard
# library.
CODE = "DVH1-0WEJ-5X1T-9R70"
CROCKFORD = re.compile(r"[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){3}")


def test_the_setup_code_is_four_groups_of_four_from_crockfords_alphabet() -> None:
    code = setup_code(SECRET, ORG)
    assert code == CODE
    assert CROCKFORD.fullmatch(code)


def test_the_setup_code_depends_on_the_secret_and_the_organisation() -> None:
    assert setup_code(SECRET, ORG) == setup_code(SECRET, ORG)
    assert setup_code("t" * 40, ORG) == "PMRX-WJSG-2AY7-KY0A"
    assert setup_code(SECRET, uuid.UUID("0192f5a0-0000-7000-8000-000000000001")) != CODE


@pytest.mark.parametrize(
    "entered",
    [
        CODE,
        CODE.lower(),
        CODE.replace("-", ""),
        CODE.replace("-", " "),
        " DVH1 0WEJ-5X1T 9R70 ",
        CODE.replace("0", "O"),
        CODE.replace("0", "o").replace("1", "I"),
        CODE.replace("1", "l").lower(),
        CODE.replace("1", "L"),
    ],
)
def test_a_setup_code_copied_by_hand_still_matches(entered: str) -> None:
    assert setup_code_matches(entered, SECRET, ORG)


@pytest.mark.parametrize(
    "entered",
    [
        "",
        "DVH1-0WEJ-5X1T-9R71",
        "DVH1-0WEJ-5X1T",
        CODE + "0",
        "PMRX-WJSG-2AY7-KY0A",
        "U" * 16,
        "\ud800" * 16,
        "a\x00b",
        "\u00df" * 16,
    ],
    ids=["empty", "one-off", "short", "long", "other-secret", "u", "surrogate", "nul", "eszett"],
)
def test_any_other_text_is_not_the_setup_code_and_never_raises(entered: str) -> None:
    assert not setup_code_matches(entered, SECRET, ORG)


@pytest.mark.parametrize(
    "entered",
    [CODE + "\n", "\t" + CODE, CODE.replace("-", "\u00a0"), "\u2003" + CODE.lower() + "\r\n"],
    ids=["newline", "tab", "no-break-space", "em-space"],
)
def test_a_setup_code_pasted_with_other_spaces_still_matches(entered: str) -> None:
    assert setup_code_matches(entered, SECRET, ORG)
