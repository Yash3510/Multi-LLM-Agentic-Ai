"""PDFs read in real child processes: by pypdfium2, and by a stand-in for the other reader."""

import importlib.util
import json
import sys
from collections.abc import Mapping, Sequence
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator
from pydantic import ValidationError

from fource.common import Settings
from fource.knowledge import (
    PDFIUM,
    ChildOutcome,
    Failed,
    Limits,
    PdfBackend,
    Read,
    Reader,
    ReasonCode,
    Rendered,
    pdf_backends,
    run_child,
)
from fource.knowledge.contract import RenderRequest
from fource.knowledge.parsers.pdf_pdfium import read_pdf

pytestmark = pytest.mark.anyio

FIXTURES = Path(__file__).parent / "fixtures"
_SPEC = importlib.util.spec_from_file_location("make_pdf", FIXTURES / "make_pdf.py")
assert _SPEC is not None and _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
make_pdf = _MODULE.make_pdf

LIMITS = Limits(max_pages=3, parse_seconds=60, scan_seconds=90)
SCHEMA = json.loads(files("fource.knowledge").joinpath("pdf-pages.schema.json").read_text("utf-8"))


def requests() -> Validator:
    """What a reading program may be sent when reading."""
    return Draft202012Validator(SCHEMA | {"$ref": "#/$defs/readRequest"})


def renders() -> Validator:
    """What a reading program may be sent when rendering."""
    return Draft202012Validator(SCHEMA | {"$ref": "#/$defs/renderRequest"})


def answers() -> Validator:
    """What a reading program may answer."""
    return Draft202012Validator(SCHEMA)


async def read(folder: Path, pages: object, **options: int) -> Read | Failed:
    path = folder / "notes.pdf"
    make_pdf(path, pages, **options)
    return await Reader(LIMITS).read(path, "pdf", folder)


async def test_each_line_comes_with_its_place_and_an_empty_page_is_textless(
    tmp_path: Path,
) -> None:
    lines = [(72, 700, "Line one, at 21 \N{DEGREE SIGN}C"), (72, 660, "A hyphen-")]
    outcome = await read(tmp_path, [[*lines, (72, 648, "ated word")], None])
    assert isinstance(outcome, Read), outcome
    assert (outcome.result.reader, outcome.result.version) == ("pypdfium2", version("pypdfium2"))
    first, empty = outcome.result.pages
    assert (first.number, first.width, first.height, first.textless) == (1, 612, 792, False)
    texts = [block.text for block in first.blocks]
    assert texts == ["Line one, at 21 \N{DEGREE SIGN}C", "A hyphen-ated word"]
    box = first.blocks[0].bbox  # from the top left: the baseline is 92 down
    assert box is not None and box[0] == pytest.approx(72, abs=2)
    assert box[1] == pytest.approx(83, abs=2) and box[3] == pytest.approx(92, abs=3)
    assert (empty.number, empty.textless, empty.blocks) == (2, True, [])
    # What the child really wrote, held to the schema a reader written apart from 4CE is.
    answer = json.loads((tmp_path / "result.json").read_text("utf-8"))
    assert not list(answers().iter_errors(answer))


async def test_a_turned_page_is_boxed_as_it_is_shown(tmp_path: Path) -> None:
    outcome = await read(tmp_path, [[(72, 700, "Turned")]], rotate=90)
    assert isinstance(outcome, Read), outcome
    [page] = outcome.result.pages
    assert (page.width, page.height) == (792, 612)
    box = page.blocks[0].bbox  # the line now runs down the page, 700 from its left
    assert box is not None and box[:2] == pytest.approx((700, 72), abs=3)
    assert box[3] - box[1] > box[2] - box[0]


async def test_more_pages_than_the_cap_is_page_limit(tmp_path: Path) -> None:
    outcome = await read(tmp_path, [None] * 5)
    assert isinstance(outcome, Failed) and outcome.code == ReasonCode.PAGE_LIMIT


def test_no_page_is_read_past_one_over_the_cap(tmp_path: Path) -> None:
    # What bounds a file of very many pages: the parent only counts what it is sent.
    path = tmp_path / "notes.pdf"
    make_pdf(path, [None] * 5)
    assert [page.number for page in read_pdf(path, 2)] == [1, 2, 3]


async def test_bytes_that_are_not_a_pdf_are_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "notes.pdf"
    path.write_bytes(b"%PDF-1.7\nnot really")
    outcome = await Reader(LIMITS).read(path, "pdf", tmp_path)
    assert outcome == Failed(ReasonCode.UNREADABLE, "The file couldn't be read as a PDF.")


SMALL = Limits(max_pages=3, parse_seconds=60, scan_seconds=90, ocr_image_px=300)


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    return int.from_bytes(data[16:20]), int.from_bytes(data[20:24])


@pytest.mark.parametrize("rotate", [0, 90])
async def test_pages_asked_for_are_rendered_within_the_size(tmp_path: Path, rotate: int) -> None:
    path = tmp_path / "scan.pdf"
    make_pdf(path, [None] * 3, rotate=rotate)
    outcome = await Reader(SMALL).render(path, [1, 3], tmp_path)
    assert isinstance(outcome, Rendered), outcome
    assert list(outcome.images) == [1, 3]
    for image in outcome.images.values():
        assert image.parent == tmp_path
        width, height = png_size(image)
        assert max(width, height) == 300 and (width > height) == (rotate == 90)


@pytest.mark.parametrize("does", ["escape", "missing", "not-png", "other-page"])
async def test_a_picture_that_is_not_what_was_asked_is_refused(tmp_path: Path, does: str) -> None:
    path = tmp_path / "scan.pdf"
    make_pdf(path, [None])
    out = tmp_path / "out"
    out.mkdir()
    (tmp_path / "x.png").write_bytes(b"\x89PNG\r\n\x1a\n")  # what "../x.png" would reach
    outcome = await Reader(SMALL, [stand_in(does)]).render(path, [1], out)
    assert isinstance(outcome, Failed) and outcome.code == ReasonCode.UNREADABLE, outcome


@pytest.mark.parametrize(
    ("pages", "good"),
    [
        ([], False),
        ([1], True),
        ([1, 2, 3, 4, 5], True),
        ([1, 2, 3, 4, 5, 6], False),
        ([0], False),  # pages count from 1
    ],
)
def test_one_to_five_pages_are_rendered_at_a_time(pages: list[int], good: bool) -> None:
    sent: dict[str, Any] = {"mode": "render", "kind": "pdf", "file": "f", "out": "o"}
    sent |= {"pages": pages, "max_side_px": 300, "seconds": 1}
    refused = bool(list(renders().iter_errors(sent)))
    assert refused != good
    if refused:
        with pytest.raises(ValidationError):
            RenderRequest.model_validate(sent)
    else:
        assert RenderRequest.model_validate(sent).pages == pages


def stand_in(does: str) -> PdfBackend:
    return PdfBackend("fake", (sys.executable, "-I", str(FIXTURES / "fake_pdf_helper.py"), does))


async def read_with(folder: Path, *readers: PdfBackend, seconds: int = 60) -> Read | Failed:
    path = folder / "notes.pdf"
    make_pdf(path, [[(72, 700, "Notes")]])
    limits = Limits(max_pages=3, parse_seconds=seconds, scan_seconds=90)
    return await Reader(limits, readers).read(path, "pdf", folder)


@pytest.mark.parametrize("does", ["good", "crash", "unreadable", "bad-json", "image"])
async def test_the_other_reader_follows_one_that_fails(tmp_path: Path, does: str) -> None:
    outcome = await read_with(tmp_path, stand_in(does), PDFIUM)
    assert isinstance(outcome, Read), outcome
    assert outcome.result.reader == ("fake" if does == "good" else "pypdfium2")


@pytest.mark.parametrize(
    ("does", "code"), [("sleep", ReasonCode.TIMEOUT), ("too-long", ReasonCode.PAGE_LIMIT)]
)
async def test_a_limit_tries_no_other_reader(tmp_path: Path, does: str, code: ReasonCode) -> None:
    other = PdfBackend("never", (str(tmp_path / "never-started"),))  # starting it would raise
    outcome = await read_with(tmp_path, stand_in(does), other, seconds=2)
    assert isinstance(outcome, Failed) and outcome.code == code, outcome


async def test_an_answer_left_behind_is_not_the_next_readers(tmp_path: Path) -> None:
    outcome = await read_with(tmp_path, stand_in("answer-then-crash"), stand_in("silent"))
    assert isinstance(outcome, Failed) and outcome.code == ReasonCode.UNREADABLE, outcome


async def test_the_other_reader_gets_only_what_is_left_of_the_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: list[float] = []

    async def spy(
        argv: Sequence[str], request: Mapping[str, Any], *, out: Path, seconds: float
    ) -> ChildOutcome:
        # What a reader is sent is what the contract says it gets.
        assert not list(requests().iter_errors(dict(request)))
        given.append(seconds)
        return await run_child(argv, request, out=out, seconds=seconds)

    monkeypatch.setattr("fource.knowledge.runner.run_child", spy)
    await read_with(tmp_path, stand_in("slow-crash"), PDFIUM)
    first, second = given
    assert first == pytest.approx(60, abs=0.1) and second <= first - 0.5


@pytest.mark.parametrize(
    ("chosen", "helper", "order"),
    [
        ("pypdfium2", False, ["pypdfium2"]),
        ("pypdfium2", True, ["pypdfium2", "pymupdf"]),
        ("pymupdf", True, ["pymupdf", "pypdfium2"]),
    ],
)
def test_the_chosen_reader_is_first_and_a_set_up_other_follows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, chosen: str, helper: bool, order: list[str]
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env file of the developer's
    program = tmp_path / "fource-pdf-helper"
    program.touch()
    given = {"knowledge_pdf_reader": chosen, "knowledge_pdf_helper": program if helper else None}
    settings = Settings.model_validate({"secret_key": "x" * 40} | given)
    assert [reader.name for reader in pdf_backends(settings)] == order
