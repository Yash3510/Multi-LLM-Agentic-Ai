"""The child process that reads one file (ADR-0049): `python -I -m fource.knowledge.reader`,
with a `ReadRequest` or a `RenderRequest` on stdin. The parsers are imported here alone, so a
file that breaks one takes down this process and nothing else."""

import sys
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

from pydantic import TypeAdapter

from fource.knowledge.contract import (
    RESULT_FILE,
    UNREADABLE_EXIT,
    Page,
    ReaderResult,
    RenderRequest,
    Request,
    UnreadableFile,
)
from fource.knowledge.kinds import Kind
from fource.knowledge.parsers import Unreadable
from fource.knowledge.parsers.office import read_docx, read_pptx, read_xlsx
from fource.knowledge.parsers.pdf_pdfium import read_pdf, render_pdf
from fource.knowledge.parsers.text import read_csv, read_md, read_txt

ADDRESS_BYTES = 2 * 1024**3
PARSERS: dict[Kind, Callable[[Path, int], list[Page]]] = {
    "txt": read_txt,
    "md": read_md,
    "csv": read_csv,
    "pdf": read_pdf,
    "docx": read_docx,
    "xlsx": read_xlsx,
    "pptx": read_pptx,
}
# The library that reads a kind, by its package's name; 4CE's own code reads the others.
LIBRARIES: dict[Kind, str] = {
    "pdf": "pypdfium2",
    "docx": "python-docx",
    "xlsx": "openpyxl",
    "pptx": "python-pptx",
}


def _limit(seconds: int) -> None:
    """Caps this process's memory and CPU time before it opens the file. Linux only: Windows
    has no such limits, and there the parent's deadline is all there is."""
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_BYTES, ADDRESS_BYTES))
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))


def main() -> None:
    request = TypeAdapter(Request).validate_json(sys.stdin.buffer.read())
    _limit(request.seconds)
    answer = Path(request.out) / RESULT_FILE
    try:
        path = Path(request.file)
        if isinstance(request, RenderRequest):
            pages = render_pdf(path, request.pages, request.max_side_px, Path(request.out))
        else:
            pages = PARSERS[request.kind](path, request.max_pages)
    except Unreadable as error:
        answer.write_text(UnreadableFile(unreadable=str(error)).model_dump_json(), encoding="utf-8")
        sys.exit(UNREADABLE_EXIT)
    library = LIBRARIES.get(request.kind)
    name, package = (library, library) if library else ("4ce-text", "fource-knowledge")
    result = ReaderResult(reader=name, version=version(package), pages=pages)
    answer.write_text(result.model_dump_json(), encoding="utf-8")


if __name__ == "__main__":
    main()
