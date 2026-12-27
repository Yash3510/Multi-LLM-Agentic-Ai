"""The installed helper as 4CE runs it: a request on stdin, the answer in its `out` folder."""

import importlib.util
import json
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from jsonschema import Draft202012Validator

KNOWLEDGE = Path(__file__).resolve().parents[3] / "core" / "knowledge"
SCHEMA = json.loads((KNOWLEDGE / "src/fource/knowledge/pdf-pages.schema.json").read_text("utf-8"))
_SPEC = importlib.util.spec_from_file_location("make_pdf", KNOWLEDGE / "tests/fixtures/make_pdf.py")
assert _SPEC is not None and _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
make_pdf = _MODULE.make_pdf
HELPER = shutil.which("fource-pdf-helper", path=str(Path(sys.executable).parent))


def run(path: Path, **request: Any) -> tuple[int, dict[str, Any]]:
    """The exit code and the answer, both sides held to the contract."""
    out = path.parent
    sent = {"kind": "pdf", "file": str(path), "out": str(out), "seconds": 60} | request
    contract = SCHEMA | {"$ref": f"#/$defs/{sent['mode']}Request"}
    Draft202012Validator(contract).validate(sent)
    assert HELPER is not None, "the helper isn't installed beside this Python"
    done = subprocess.run([HELPER], input=json.dumps(sent).encode(), timeout=60)
    answer = json.loads((out / "result.json").read_text("utf-8"))
    shape = "unreadable" if done.returncode == 3 else "result"
    Draft202012Validator(SCHEMA | {"$ref": f"#/$defs/{shape}"}).validate(answer)
    return done.returncode, answer


def test_each_line_comes_with_its_place_and_an_empty_page_is_textless(tmp_path: Path) -> None:
    path = tmp_path / "notes.pdf"
    lines = [(72, 700, "Line one, at 21 \N{DEGREE SIGN}C"), (72, 660, "Line\0 two  ")]
    make_pdf(path, [lines, None])
    code, answer = run(path, mode="read", max_pages=3)
    assert (code, answer["reader"], answer["version"]) == (0, "pymupdf", version("pymupdf"))
    first, empty = answer["pages"]
    assert (first["number"], first["width"], first["height"]) == (1, 612, 792)
    texts = [block["text"] for block in first["blocks"]]
    # A NUL can't be stored, so none is sent.
    assert not first["textless"] and texts == ["Line one, at 21 \N{DEGREE SIGN}C", "Line two"]
    left, top, _, bottom = first["blocks"][0]["bbox"]  # from the top left: the baseline is 92 down
    assert left == pytest.approx(72, abs=2) and 77 < top < 86 and 92 <= bottom < 97
    assert (empty["number"], empty["textless"], empty["blocks"]) == (2, True, [])


def test_a_turned_page_is_boxed_as_it_is_shown(tmp_path: Path) -> None:
    path = tmp_path / "notes.pdf"
    make_pdf(path, [[(72, 700, "Turned")]], rotate=90)
    [page] = run(path, mode="read", max_pages=3)[1]["pages"]
    assert (page["width"], page["height"]) == (792, 612)
    left, top, right, bottom = page["blocks"][0]["bbox"]  # down the page, 700 from its left
    assert left < 700 < right and top == pytest.approx(72, abs=2) and bottom - top > right - left


def test_no_page_is_read_past_one_over_the_cap(tmp_path: Path) -> None:
    path = tmp_path / "notes.pdf"
    make_pdf(path, [None] * 5)
    answer = run(path, mode="read", max_pages=2)[1]
    assert [page["number"] for page in answer["pages"]] == [1, 2, 3]


@pytest.mark.parametrize("rotate", [0, 90])
def test_pages_asked_for_are_rendered_within_the_size(tmp_path: Path, rotate: int) -> None:
    path = tmp_path / "scan.pdf"
    make_pdf(path, [None] * 3, rotate=rotate)
    code, answer = run(path, mode="render", pages=[1, 3], max_side_px=300)
    assert code == 0 and [page["number"] for page in answer["pages"]] == [1, 3]
    for page in answer["pages"]:
        data = (tmp_path / page["image"]).read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        width, height = int.from_bytes(data[16:20]), int.from_bytes(data[20:24])
        assert max(width, height) == 300 and (width > height) == (rotate == 90)


@pytest.mark.parametrize("what", ["broken", "locked", "a picture"])
def test_a_file_it_cannot_read_says_so(tmp_path: Path, what: str) -> None:
    path = tmp_path / "notes.pdf"
    if what == "broken":
        path.write_bytes(b"%PDF-1.7\nnot really")
    elif what == "locked":
        document = pymupdf.open()
        document.new_page()
        document.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="made-up-for-a-test")
    else:  # MuPDF opens other formats too, whatever it is told the file is
        path.write_bytes(pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 9, 9), False).tobytes("png"))
    code, answer = run(path, mode="read", max_pages=3)
    assert code == 3 and answer == {"unreadable": "The file couldn't be read as a PDF."}
