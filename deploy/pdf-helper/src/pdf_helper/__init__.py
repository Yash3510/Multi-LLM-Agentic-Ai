"""PDFs read with PyMuPDF, as a program of its own (ADR-0024). AGPL-3.0-or-later.

4CE starts it as a child process and knows it only by its contract
(`core/knowledge/src/fource/knowledge/pdf-pages.schema.json`): one JSON request on stdin; the
pages in `result.json` in the request's `out` folder and exit 0, or `unreadable` there and exit 3.
Any other exit is a crash. Each line of text is one block, boxed in points from the top left of
the page as it is shown."""

import json
import sys
from pathlib import Path
from typing import Any

import pymupdf

RESULT_FILE = "result.json"
UNREADABLE_EXIT = 3
NOT_A_PDF = "The file couldn't be read as a PDF."
ADDRESS_BYTES = 2 * 1024**3


def main() -> None:
    request = json.loads(sys.stdin.buffer.read())  # from the parent, which wrote it
    _limit(request["seconds"])
    out = Path(request["out"])
    document = _open(request["file"])
    if document is None:
        (out / RESULT_FILE).write_text(json.dumps({"unreadable": NOT_A_PDF}), encoding="utf-8")
        sys.exit(UNREADABLE_EXIT)
    if request["mode"] == "render":
        pages = _render(document, request["pages"], request["max_side_px"], out)
    else:
        pages = _read(document, request["max_pages"])
    answer = {"reader": "pymupdf", "version": pymupdf.__version__, "pages": pages}
    (out / RESULT_FILE).write_text(json.dumps(answer), encoding="utf-8")


def _limit(seconds: int) -> None:
    """Caps this process's memory and CPU time before it opens the file. Linux only: elsewhere
    the parent's deadline is all there is."""
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_BYTES, ADDRESS_BYTES))
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))


def _open(path: str) -> pymupdf.Document | None:
    try:
        document = pymupdf.open(path, filetype="pdf")
    except pymupdf.FileDataError:  # broken
        return None
    # MuPDF opens other formats whatever it is told, and a password hides a PDF's pages.
    return document if document.is_pdf and not document.needs_pass else None


def _read(document: pymupdf.Document, max_pages: int) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    # One page past the cap is enough to say there are too many.
    for number in range(1, min(document.page_count, max_pages + 1) + 1):
        page = document[number - 1]
        pages.append(_page(page, number, _lines(page), None))
    return pages


def _render(
    document: pymupdf.Document, numbers: list[int], max_side_px: int, out: Path
) -> list[dict[str, Any]]:
    """Each page asked for as a PNG in `out`, its longer side `max_side_px` pixels."""
    pages: list[dict[str, Any]] = []
    for number in numbers:
        page = document[number - 1]
        # MuPDF rounds a picture's size up, so aim half a pixel short.
        scale = (max_side_px - 0.5) / max(page.rect.width, page.rect.height, 1)
        name = f"page-{number}.png"
        page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(out / name)
        pages.append(_page(page, number, [], name))
    return pages


def _page(
    page: pymupdf.Page, number: int, blocks: list[dict[str, Any]], image: str | None
) -> dict[str, Any]:
    width, height = page.rect.width, page.rect.height
    found = {"number": number, "width": width, "height": height, "image": image}
    return found | {"blocks": blocks, "textless": not blocks}


def _lines(page: pymupdf.Page) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for group in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        for line in group["lines"]:
            # The tables take no NUL, so the contract refuses one.
            text = "".join(span["text"] for span in line["spans"]).replace("\0", "").strip()
            if text:
                # MuPDF places text on the page as stored; the box is wanted as shown.
                box = pymupdf.Rect(line["bbox"]) * page.rotation_matrix
                blocks.append({"kind": "text", "text": text, "bbox": list(box)})
    return blocks
