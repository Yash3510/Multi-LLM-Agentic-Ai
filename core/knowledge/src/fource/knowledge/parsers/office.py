"""Word, Excel and PowerPoint files. A Word file is one page, a workbook a page per sheet and a
presentation a page per slide. None says where its text stands, so no block has a box, and
pictures are not read."""

import zipfile
from collections.abc import Generator, Iterable, Iterator
from contextlib import closing, contextmanager
from itertools import groupby, islice
from pathlib import Path

import docx
import openpyxl
import pptx
from docx.oxml.ns import qn
from docx.oxml.xmlchemy import BaseOxmlElement
from docx.table import Table
from docx.text.paragraph import Paragraph
from pptx.shapes.autoshape import Shape
from pptx.shapes.base import BaseShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.group import GroupShape

from fource.knowledge.contract import Block, Page
from fource.knowledge.parsers import Unreadable

UNPACKED_BYTES = 512 * 1024**2
MAX_PARTS = 10_000
# Word wraps text in these, and python-docx walks past what is inside them.
_WRAPPERS = ("sdt", "ins", "moveTo", "smartTag", "customXml", "fldSimple", "dir", "bdo")


@contextmanager
def _opening(path: Path, what: str) -> Generator[None]:
    """Around all of one file's reading. A zip that unpacks past the caps is refused by its
    directory, before a library opens it; none reads more of a part than the directory says."""
    try:
        with zipfile.ZipFile(path) as package:
            parts = package.infolist()
        if len(parts) > MAX_PARTS or sum(part.file_size for part in parts) > UNPACKED_BYTES:
            raise Unreadable("Unpacked, the file is over 512 MiB or 10,000 parts.")
        yield
    except Unreadable:
        raise
    except Exception as error:  # a broken file fails these libraries in many ways
        raise Unreadable(f"The file couldn't be read as {what}.") from error


def read_docx(path: Path, max_pages: int) -> list[Page]:
    """Headings, paragraphs and table rows, in the body's order. Headers, footers, footnotes
    and text boxes are left out."""
    with _opening(path, "a Word file"):
        document = docx.Document(str(path))
        _unwrap(document.element)
        return [_page(1, _word(document.iter_inner_content()))]


def _unwrap(root: BaseOxmlElement) -> None:
    """Puts what each wrapper holds where the wrapper stood, outer ones first."""
    for wrapper in root.xpath(" | ".join(f".//w:{tag}" for tag in _WRAPPERS)):
        content = wrapper.find(qn("w:sdtContent")) if wrapper.tag == qn("w:sdt") else wrapper
        for held in [] if content is None else list(content):
            wrapper.addprevious(held)
        wrapper.getparent().remove(wrapper)


def _word(items: Iterable[Paragraph | Table]) -> Iterator[Block]:
    for item in items:
        if isinstance(item, Table):
            for row in item.rows:
                cells = [next(same) for _, same in groupby(row.cells, key=id)]  # merged: once
                texts = (_word(cell.iter_inner_content()) for cell in cells)  # tables nest
                yield from _row("\n".join(block.text for block in found) for found in texts)
        elif text := item.text.strip():
            style = (item.style and item.style.name) or ""
            heading = style == "Title" or style.startswith("Heading")
            yield Block(kind="heading" if heading else "text", text=text, bbox=None)


def read_xlsx(path: Path, max_pages: int) -> list[Page]:
    """Each row with something in it is one block, as in a CSV file. A formula gives the value
    saved with it."""
    with _opening(path, "an Excel file"), path.open("rb") as file:
        # By name, openpyxl would want the name to end .xlsx.
        with closing(openpyxl.load_workbook(file, read_only=True, data_only=True)) as book:
            pages: list[Page] = []
            # One page past the cap is enough to say there are too many.
            for number, sheet in enumerate(book.worksheets[: max_pages + 1], 1):
                sheet.reset_dimensions()  # a file may record a size smaller than the sheet
                rows = sheet.iter_rows(values_only=True)
                texts = (["" if value is None else str(value) for value in row] for row in rows)
                pages.append(_page(number, (block for row in texts for block in _row(row))))
            return pages


def read_pptx(path: Path, max_pages: int) -> list[Page]:
    """Each slide's text frames and table rows, those in groups too. Notes are left out."""
    with _opening(path, "a PowerPoint file"):
        slides = islice(pptx.Presentation(str(path)).slides, max_pages + 1)
        pages: list[Page] = []
        for number, slide in enumerate(slides, 1):
            title = slide.shapes.title
            pages.append(_page(number, _slide(slide.shapes, title and title.shape_id)))
        return pages


def _slide(shapes: Iterable[BaseShape], title: int | None) -> Iterator[Block]:
    for shape in shapes:
        if isinstance(shape, GroupShape):
            yield from _slide(shape.shapes, title)
        elif isinstance(shape, GraphicFrame) and shape.has_table:
            for row in shape.table.rows:
                yield from _row(cell.text.replace("\v", "\n") for cell in row.cells)
        elif isinstance(shape, Shape) and shape.has_text_frame:
            if text := shape.text_frame.text.replace("\v", "\n").strip():  # \v: a line break
                heading = shape.shape_id == title
                yield Block(kind="heading" if heading else "text", text=text, bbox=None)


def _row(cells: Iterable[str]) -> Iterator[Block]:
    """A table's or sheet's row as a block, its cells apart by tabs; an empty one is none."""
    text = "\t".join(cells).rstrip("\t")
    if text.strip():
        yield Block(kind="row", text=text, bbox=None)


def _page(number: int, blocks: Iterable[Block]) -> Page:
    found = list(blocks)
    return Page(number=number, width=0, height=0, blocks=found, textless=False, image=None)
