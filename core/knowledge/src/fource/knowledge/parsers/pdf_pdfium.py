"""PDFs read with PDFium. Each line of text is one block, boxed in points from the top left of
the page as it is shown, turned and cropped as the file says. A page with no line is
`textless`."""

import ctypes
from collections.abc import Sequence
from itertools import groupby
from pathlib import Path

import pypdfium2

from fource.knowledge.contract import Block, Page
from fource.knowledge.parsers import Unreadable

NOT_A_PDF = "The file couldn't be read as a PDF."
_LINE_ENDS = (ord("\r"), ord("\n"))
_BROKEN_HYPHEN = 2  # PDFium's code for a hyphen it joined two lines at
_FINE = 100  # FPDF_PageToDevice gives whole numbers: ask in hundredths of a point


def read_pdf(path: Path, max_pages: int) -> list[Page]:
    try:
        pdf = pypdfium2.PdfDocument(path)
        # One page past the cap is enough to say there are too many.
        return [_page(pdf[index], index + 1) for index in range(min(len(pdf), max_pages + 1))]
    except pypdfium2.PdfiumError as error:  # broken, or behind a password
        raise Unreadable(NOT_A_PDF) from error


def render_pdf(path: Path, pages: Sequence[int], max_side_px: int, out: Path) -> list[Page]:
    """Each page asked for as a PNG in `out`, its longer side `max_side_px` pixels."""
    try:
        pdf = pypdfium2.PdfDocument(path)
        return [_picture(pdf[number - 1], number, max_side_px, out) for number in pages]
    except pypdfium2.PdfiumError as error:
        raise Unreadable(NOT_A_PDF) from error


def _picture(page: pypdfium2.PdfPage, number: int, max_side_px: int, out: Path) -> Page:
    width, height = page.get_size()
    # PDFium rounds a picture's size up, so aim half a pixel short.
    scale = (max_side_px - 0.5) / max(width, height, 1)
    name = f"page-{number}.png"
    page.render(scale=scale).to_pil().save(out / name)
    found = {"number": number, "width": width, "height": height, "image": name}
    return Page.model_validate(found | {"blocks": [], "textless": True}, context={"mode": "render"})


def _page(page: pypdfium2.PdfPage, number: int) -> Page:
    width, height = page.get_size()
    text = page.get_textpage()
    codes = [pypdfium2.raw.FPDFText_GetUnicode(text, index) for index in range(text.count_chars())]
    lines = groupby(range(len(codes)), key=lambda index: codes[index] in _LINE_ENDS)
    blocks = [_line(page, text, codes, list(run)) for ends, run in lines if not ends]
    found = [block for block in blocks if block is not None]
    return Page(
        number=number,
        width=width,
        height=height,
        blocks=found,
        textless=not found,
        image=None,
    )


def _line(
    page: pypdfium2.PdfPage, text: pypdfium2.PdfTextPage, codes: list[int], indexes: list[int]
) -> Block | None:
    """A line's block, or None when there is nothing to read in it."""
    marked = [
        (index, "-" if codes[index] == _BROKEN_HYPHEN else chr(codes[index]))
        for index in indexes
        if codes[index]
    ]  # a 0 is a character the font can't name
    line = "".join(char for _, char in marked)
    # The codes may be UTF-16 halves; a lone one can't be stored.
    line = line.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace").strip()
    if not line:
        return None
    # One box in the page's own space, then turned: a few calls a line, not a few a character.
    boxes = [text.get_charbox(index) for index, char in marked if not char.isspace()]
    lefts, bottoms, rights, tops = zip(*boxes, strict=True)
    corners = _shown(page, min(lefts), max(tops)), _shown(page, max(rights), min(bottoms))
    across, down = zip(*corners, strict=True)
    box = (min(across), min(down), max(across), max(down))
    return Block(kind="text", text=line, bbox=box)


def _shown(page: pypdfium2.PdfPage, x: float, y: float) -> tuple[float, float]:
    """A point of the page's own space as one of the page as shown, from its top left."""
    width, height = page.get_size()
    across, down = ctypes.c_int(), ctypes.c_int()
    size = round(width * _FINE), round(height * _FINE)
    pypdfium2.raw.FPDF_PageToDevice(page, 0, 0, *size, 0, x, y, across, down)
    return across.value / _FINE, down.value / _FINE
