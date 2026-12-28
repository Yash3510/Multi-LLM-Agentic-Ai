"""Runs a reading child under one deadline and says how it ended (ADR-0049). Nothing the child
writes is believed until it fits the contract, and its output is thrown away unread, since it
can quote the document."""

import json
import math
import os
import signal
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Self

import anyio
from pydantic import BaseModel

from fource.common import Settings
from fource.knowledge.contract import (
    RESULT_FILE,
    UNREADABLE_EXIT,
    ReaderResult,
    ReadRequest,
    RenderRequest,
    UnreadableFile,
)
from fource.knowledge.kinds import Kind
from fource.knowledge.values import ReasonCode

RESULT_BYTES = 256 * 1024 * 1024
WHY_CHARS = 500  # of a child's reason: documents.reason holds 1,000
_READER = (sys.executable, "-I", "-m", "fource.knowledge.reader")
_PNG = b"\x89PNG\r\n\x1a\n"
_PNG_BYTES = 20 * 1024 * 1024  # the most the model gateway takes as one image


@dataclass(frozen=True)
class PdfBackend:
    """A program that reads PDFs: what it is chosen by, and how it is started."""

    name: str
    argv: tuple[str, ...]


PDFIUM = PdfBackend("pypdfium2", _READER)


def pdf_backends(settings: Settings) -> tuple[PdfBackend, ...]:
    """The chosen PDF reader, then the other where it is set up, as its fallback."""
    readers = {PDFIUM.name: PDFIUM}
    if settings.knowledge_pdf_helper is not None:
        helper = (str(settings.knowledge_pdf_helper),)
        readers["pymupdf"] = PdfBackend("pymupdf", helper)
    chosen = readers.pop(settings.knowledge_pdf_reader)
    return (chosen, *readers.values())


@dataclass(frozen=True)
class Finished:
    result: ReaderResult


@dataclass(frozen=True)
class ChildUnreadable:
    reason: str


@dataclass(frozen=True)
class Crashed:
    """It died, or what it left isn't an answer."""


@dataclass(frozen=True)
class TimedOut:
    pass


ChildOutcome = Finished | ChildUnreadable | Crashed | TimedOut


async def run_child(
    argv: Sequence[str],
    request: Mapping[str, object],
    *,
    out: Path,
    seconds: float,
    max_result_bytes: int = RESULT_BYTES,
) -> ChildOutcome:
    """Sends `request` to the child on stdin and reads what it left in `out`. In a thread, as
    a selector event loop on Windows has no subprocesses."""
    run = partial(_run, argv, request, out=out, seconds=seconds, max_result_bytes=max_result_bytes)
    return await anyio.to_thread.run_sync(run)


def _run(
    argv: Sequence[str],
    request: Mapping[str, object],
    *,
    out: Path,
    seconds: float,
    max_result_bytes: int,
) -> ChildOutcome:
    answer = out / RESULT_FILE
    answer.unlink(missing_ok=True)  # an earlier reader's answer is not this one's
    process = subprocess.Popen(
        argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,  # on POSIX, a group of its own to kill
    )
    try:
        process.communicate(json.dumps(request).encode(), timeout=seconds)
    except subprocess.TimeoutExpired:
        return TimedOut()
    finally:
        if process.returncode is None:
            _kill(process)

    if process.returncode not in (0, UNREADABLE_EXIT) or not answer.is_file():
        return Crashed()
    if answer.stat().st_size > max_result_bytes:
        return Crashed()
    try:
        if process.returncode == UNREADABLE_EXIT:
            why = UnreadableFile.model_validate_json(answer.read_bytes()).unreadable
            return ChildUnreadable(why[:WHY_CHARS])
        context = {"mode": request.get("mode")}
        result = ReaderResult.model_validate_json(answer.read_bytes(), context=context)
    except ValueError:  # not JSON, or outside the contract
        return Crashed()
    if request.get("mode") == "render":
        # The pages asked for and no others, each with its picture there.
        numbers = [page.number for page in result.pages]
        if numbers != request.get("pages") or not all(
            page.image and _is_png(out / page.image) for page in result.pages
        ):
            return Crashed()
    return Finished(result)


def _is_png(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size > _PNG_BYTES:
        return False
    with path.open("rb") as file:
        return file.read(len(_PNG)) == _PNG


def _kill(process: subprocess.Popen[bytes]) -> None:
    """The child, and on POSIX all it started."""
    if sys.platform != "win32":
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.kill()
    process.wait()


@dataclass(frozen=True)
class Limits:
    max_pages: int
    parse_seconds: int
    scan_seconds: int  # the scanner's whole time for one file, which ingest's lease allows for
    ocr_max_pages: int = 200  # text-less pages of one document; 0: no cap
    ocr_page_seconds: int = 120  # one page's model call
    ocr_image_px: int = 1600  # a page picture's longer side

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        return cls(
            max_pages=settings.knowledge_max_pages,
            parse_seconds=settings.knowledge_parse_seconds,
            scan_seconds=settings.clamav_timeout_seconds,
            ocr_max_pages=settings.knowledge_ocr_max_pages,
            ocr_page_seconds=settings.knowledge_ocr_page_seconds,
            ocr_image_px=settings.knowledge_ocr_image_px,
        )


@dataclass(frozen=True)
class Read:
    result: ReaderResult


@dataclass(frozen=True)
class Failed:
    code: ReasonCode
    reason: str  # in plain words, for whoever added the document


@dataclass(frozen=True)
class Rendered:
    images: dict[int, Path]  # each page's PNG, by page number


class Reader:
    """Reads one file in a child process. A PDF one reader fails on is given to the next."""

    def __init__(self, limits: Limits, pdf: Sequence[PdfBackend] = (PDFIUM,)) -> None:
        self._limits = limits
        self._pdf = tuple(pdf)

    async def read(self, path: Path, kind: Kind, out: Path) -> Read | Failed:
        """`out` is an empty folder of the caller's, for the child's answer."""
        max_pages = self._limits.max_pages

        def request(seconds: int) -> ReadRequest:
            return ReadRequest(
                mode="read",
                kind=kind,
                file=str(path),
                out=str(out),
                max_pages=max_pages,
                seconds=seconds,
            )

        readers = [each.argv for each in self._pdf] if kind == "pdf" else [_READER]
        match await self._ask(readers, request, out):
            case Finished(result) if len(result.pages) > max_pages:
                return Failed(ReasonCode.PAGE_LIMIT, f"The file has more than {max_pages} pages.")
            case Finished(result):
                return Read(result)
            case failed:
                return self._failure(failed)

    async def render(self, path: Path, pages: Sequence[int], out: Path) -> Rendered | Failed:
        """Pictures of a PDF's pages, 1 to 5 of them in rising order, left in `out`, an empty
        folder of the caller's."""

        def request(seconds: int) -> RenderRequest:
            return RenderRequest(
                mode="render",
                kind="pdf",
                file=str(path),
                out=str(out),
                pages=list(pages),
                max_side_px=self._limits.ocr_image_px,
                seconds=seconds,
            )

        match await self._ask([each.argv for each in self._pdf], request, out):
            case Finished(result):
                found = {page.number: out / page.image for page in result.pages if page.image}
                return Rendered(found)
            case failed:
                return self._failure(failed)

    async def _ask(
        self,
        readers: Sequence[tuple[str, ...]],
        request: Callable[[int], BaseModel],
        out: Path,
    ) -> ChildOutcome:
        """The first reader's answer, or the next's where one fails on the file."""
        deadline = anyio.current_time() + self._limits.parse_seconds  # one for every reader

        async def attempt(argv: tuple[str, ...]) -> ChildOutcome:
            left = deadline - anyio.current_time()
            sent = request(max(1, math.ceil(left))).model_dump()
            return await run_child(argv, sent, out=out, seconds=left)

        first, *others = readers
        outcome = await attempt(first)
        for argv in others:
            # A limit reached is not tried again: a hostile file would take the time twice.
            if isinstance(outcome, Finished | TimedOut):
                break
            outcome = await attempt(argv)
        return outcome

    def _failure(self, outcome: ChildUnreadable | Crashed | TimedOut) -> Failed:
        match outcome:
            case TimedOut():
                seconds = self._limits.parse_seconds
                reason = f"Reading the file took more than {seconds} seconds."
                return Failed(ReasonCode.TIMEOUT, reason)
            case ChildUnreadable(reason):
                return Failed(ReasonCode.UNREADABLE, reason)
            case Crashed():
                return Failed(ReasonCode.UNREADABLE, "The file couldn't be read.")
