"""Word, Excel and PowerPoint files, made here and read in real child processes."""

import zipfile
from collections.abc import Callable
from pathlib import Path

import docx
import openpyxl
import pptx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from pptx.shapes.autoshape import Shape
from pptx.util import Emu

from fource.knowledge import Failed, Kind, Limits, Read, Reader, ReasonCode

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
    inner = table.cell(1, 2).add_table(rows=1, cols=2)
    inner.cell(0, 0).text, inner.cell(0, 1).text = "x", "y"
    document.add_paragraph("After the table.")
    # A content control around a paragraph, part of it an insertion not yet accepted.
    control = (
        f"<w:sdt {nsdecls('w')}><w:sdtContent><w:p><w:r><w:t>In a control</w:t></w:r>"
        '<w:ins w:id="1" w:author="a"><w:r><w:t>, inserted.</w:t></w:r></w:ins>'
        "</w:p></w:sdtContent></w:sdt>"
    )
    document.element.xpath("w:body/w:sectPr")[0].addprevious(parse_xml(control))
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
    for index, text in enumerate(["Plan", "one\vtwo\nthree"]):
        placeholder = first.placeholders[index]
        assert isinstance(placeholder, Shape)
        placeholder.text_frame.text = text
    second = deck.slides.add_slide(deck.slide_layouts[6])  # blank
    group = second.shapes.add_group_shape()
    box = Emu(0), Emu(0), Emu(100), Emu(100)
    group.shapes.add_textbox(*box).text_frame.text = "grouped"
    table = second.shapes.add_table(1, 2, *box).table
    table.cell(0, 0).text, table.cell(0, 1).text = "a", "b"
    deck.save(str(path))


MAKE: dict[Kind, Callable[[Path], None]] = {"docx": word, "xlsx": excel, "pptx": powerpoint}


async def read(folder: Path, kind: Kind, max_pages: int = 20) -> Read | Failed:
    """The file is named as ingest names its copy, with no extension."""
    limits = Limits(max_pages=max_pages, parse_seconds=60, scan_seconds=90)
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
                    ("row", "bolt\tsteel\tM8\nx\ty"),
                    ("text", "After the table."),
                    ("text", "In a control, inserted."),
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


def zeros(package: zipfile.ZipFile) -> None:
    """A part past the unpacked cap, which compresses to about half a MiB."""
    with package.open("word/zeros", "w") as part:
        for _ in range(513):
            part.write(bytes(1024**2))


def crowd(package: zipfile.ZipFile) -> None:
    for number in range(10_000):
        package.writestr(f"word/{number}", b"")


@pytest.mark.parametrize("stuff", [zeros, crowd])
async def test_a_zip_past_the_unpacked_caps_is_unreadable(
    tmp_path: Path, stuff: Callable[[zipfile.ZipFile], None]
) -> None:
    word(tmp_path / "file")  # a good Word file, but for what is added: nothing reads that part
    with zipfile.ZipFile(tmp_path / "file", "a", zipfile.ZIP_DEFLATED) as package:
        stuff(package)
    reason = "Unpacked, the file is over 512 MiB or 10,000 parts."
    assert await read(tmp_path, "docx") == Failed(ReasonCode.UNREADABLE, reason)


@pytest.mark.parametrize(
    ("kind", "what"),
    [("docx", "a Word file"), ("xlsx", "an Excel file"), ("pptx", "a PowerPoint file")],
)
async def test_a_zip_that_is_not_that_office_file_is_unreadable(
    tmp_path: Path, kind: Kind, what: str
) -> None:
    with zipfile.ZipFile(tmp_path / "file", "w") as package:
        package.writestr("notes.txt", "Nothing of an Office file.")
    reason = f"The file couldn't be read as {what}."
    assert await read(tmp_path, kind) == Failed(ReasonCode.UNREADABLE, reason)


@pytest.mark.parametrize("kind", ["xlsx", "pptx"])
async def test_sheets_and_slides_count_against_the_page_cap(tmp_path: Path, kind: Kind) -> None:
    MAKE[kind](tmp_path / "file")
    reason = "The file has more than 1 pages."
    assert await read(tmp_path, kind, max_pages=1) == Failed(ReasonCode.PAGE_LIMIT, reason)


async def test_a_sheet_that_records_too_small_a_size_is_read_whole(tmp_path: Path) -> None:
    excel(tmp_path / "book")
    with zipfile.ZipFile(tmp_path / "book") as book:
        parts = {name: book.read(name) for name in book.namelist()}
    sheet = "xl/worksheets/sheet1.xml"
    assert b'<dimension ref="A1:C3"' in parts[sheet]
    parts[sheet] = parts[sheet].replace(b'<dimension ref="A1:C3"', b'<dimension ref="A1"')
    with zipfile.ZipFile(tmp_path / "file", "w") as book:
        for name, part in parts.items():
            book.writestr(name, part)
    outcome = await read(tmp_path, "xlsx")
    assert isinstance(outcome, Read), outcome
    assert [block.text for block in outcome.result.pages[0].blocks] == ["name\tcount", "bolt\t4"]
