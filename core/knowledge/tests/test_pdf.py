"""PDFs read in real child processes: by pypdfium2."""

import importlib.util
from importlib.metadata import version
from pathlib import Path

import pytest

from fource.knowledge import Failed, Limits, Read, Reader, ReasonCode

pytestmark = pytest.mark.anyio

FIXTURES = Path(__file__).parent / "fixtures"
_SPEC = importlib.util.spec_from_file_location("make_pdf", FIXTURES / "make_pdf.py")
assert _SPEC is not None and _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
make_pdf = _MODULE.make_pdf

LIMITS = Limits(max_pages=3, parse_seconds=60, scan_seconds=90)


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


async def test_bytes_that_are_not_a_pdf_are_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "notes.pdf"
    path.write_bytes(b"%PDF-1.7\nnot really")
    outcome = await Reader(LIMITS).read(path, "pdf", tmp_path)
    assert outcome == Failed(ReasonCode.UNREADABLE, "The file couldn't be read as a PDF.")
