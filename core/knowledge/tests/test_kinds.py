import pytest

from fource.knowledge import KINDS, Kind, first_bytes_match, kind_of


def test_the_kind_comes_from_the_extension() -> None:
    assert kind_of("notes.txt") == "txt"
    assert kind_of("Read Me.MD") == "md"
    assert kind_of("readings.final.Csv") == "csv"
    assert kind_of("Manual.PDF") == "pdf"
    for name in ("setup.exe", "notes.txt.exe", "notes", "txt", ""):
        assert kind_of(name) is None


@pytest.mark.parametrize("kind", [kind for kind in KINDS if kind != "pdf"])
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


def test_a_pdf_starts_with_its_signature() -> None:
    assert first_bytes_match("pdf", b"%PDF-1.7\n\x00\xff", complete=False)
    for head in (b"", b"%PDF", b" %PDF-1.7", b"plain text"):
        assert not first_bytes_match("pdf", head, complete=True)
