import pytest

from fource.knowledge import Kind, first_bytes_match, kind_of


def test_the_kind_comes_from_the_extension() -> None:
    assert kind_of("notes.txt") == "txt"
    assert kind_of("Read Me.MD") == "md"
    assert kind_of("readings.final.Csv") == "csv"
    assert kind_of("Manual.PDF") == "pdf"
    assert kind_of("Minutes.DOCX") == "docx"
    assert kind_of("readings.xlsx") == "xlsx"
    assert kind_of("plan.pptx") == "pptx"
    for name in ("setup.exe", "notes.txt.exe", "notes", "txt", ""):
        assert kind_of(name) is None


@pytest.mark.parametrize("kind", ["txt", "md", "csv"])
def test_text_must_be_utf8_without_nul(kind: Kind) -> None:
    text = "Temperature: 21 \N{DEGREE SIGN}C\n".encode()
    assert first_bytes_match(kind, text, complete=True)
    assert first_bytes_match(kind, b"", complete=True)  # reading it will find no text
    for bad in (b"a\x00b", b"\xff\xfeh\x00i\x00", b"caf\xe9 au lait", b"\xed\xa0\x80"):
        assert not first_bytes_match(kind, bad, complete=True)
        assert not first_bytes_match(kind, bad, complete=False)
    # A character of several bytes cut where the head ends is fine, but not where the file does.
    cut = "caf\N{LATIN SMALL LETTER E WITH ACUTE}".encode()[:-1]
    assert first_bytes_match(kind, cut, complete=False)
    assert not first_bytes_match(kind, cut, complete=True)


@pytest.mark.parametrize(
    ("kind", "signature"),
    [("pdf", b"%PDF-"), ("docx", b"PK\3\4"), ("xlsx", b"PK\3\4"), ("pptx", b"PK\3\4")],
)
def test_a_binary_kind_starts_with_its_signature(kind: Kind, signature: bytes) -> None:
    assert first_bytes_match(kind, signature + b"\n\x00\xff", complete=False)
    for head in (b"", signature[:-1], b" " + signature, b"plain text"):
        assert not first_bytes_match(kind, head, complete=True)
