"""Word, Excel and PowerPoint files, made here and read in real child processes."""

from collections.abc import Callable
from pathlib import Path

import docx
import openpyxl
import pptx
import pytest

from fource.knowledge import Failed, Kind, Limits, Read, Reader

pytestmark = pytest.mark.anyio


def word(path: Path) -> None:
    document = docx.Document()
    document.add_heading("Minutes", level=0)
    document.add_heading("Scope", level=2)
    document.add_paragraph("First paragraph.")
    document.add_paragraph("  ")
    table = document.add_table(rows=2, cols=3)
    table.cell(0, 0).text = "name"
    table.cell(0, 1).merge(table.cell(0, 2)).text = "note"
    for column, text in enumerate(["bolt", "steel", "M8"]):
        table.cell(1, column).text = text
    document.add_paragraph("After the table.")
    document.save(str(path))


def excel(path: Path) -> None:
    book = openpyxl.Workbook()
    first = book.worksheets[0]
    for row in (["name", "count", None], [], ["bolt", 4]):
        first.append(row)
    book.create_sheet("Two").append([None, "late", True])
    book.create_sheet("Empty")
    book.save(path)


def powerpoint(path: Path) -> None:
    deck = pptx.Presentation()
    first = deck.slides.add_slide(deck.slide_layouts[1])  # a title and a body
    first.placeholders[0].text_frame.text = "Plan"
    first.placeholders[1].text_frame.text = "one\vtwo\nthree"
    second = deck.slides.add_slide(deck.slide_layouts[6])  # blank
    group = second.shapes.add_group_shape()
    group.shapes.add_textbox(0, 0, 100, 100).text_frame.text = "grouped"
    table = second.shapes.add_table(1, 2, 0, 0, 100, 100).table
    table.cell(0, 0).text, table.cell(0, 1).text = "a", "b"
    deck.save(str(path))


MAKE: dict[Kind, Callable[[Path], None]] = {"docx": word, "xlsx": excel, "pptx": powerpoint}


async def read(folder: Path, kind: Kind) -> Read | Failed:
    """The file is named as ingest names its copy, with no extension."""
    limits = Limits(max_pages=20, parse_seconds=60, scan_seconds=90)
    return await Reader(limits).read(folder / "file", kind, folder)


@pytest.mark.parametrize(
    ("kind", "package", "pages"),
    [
        (
            "docx",
            "python-docx",
            [
                [
                    ("heading", "Minutes"),
                    ("heading", "Scope"),
                    ("text", "First paragraph."),
                    ("row", "name\tnote"),
                    ("row", "bolt\tsteel\tM8"),
                    ("text", "After the table."),
                ]
            ],
        ),
        (
            "xlsx",
            "openpyxl",
            [[("row", "name\tcount"), ("row", "bolt\t4")], [("row", "\tlate\tTrue")], []],
        ),
        (
            "pptx",
            "python-pptx",
            [
                [("heading", "Plan"), ("text", "one\ntwo\nthree")],
                [("text", "grouped"), ("row", "a\tb")],
            ],
        ),
    ],
)
async def test_an_office_file_keeps_its_structure(
    tmp_path: Path, kind: Kind, package: str, pages: list[list[tuple[str, str]]]
) -> None:
    MAKE[kind](tmp_path / "file")
    outcome = await read(tmp_path, kind)
    assert isinstance(outcome, Read), outcome
    assert outcome.result.reader == package and outcome.result.version
    found = [[(block.kind, block.text) for block in page.blocks] for page in outcome.result.pages]
    assert found == pages
    assert [page.number for page in outcome.result.pages] == list(range(1, len(pages) + 1))
