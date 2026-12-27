"""Runs a reading child under one deadline and says how it ended (ADR-0049). Nothing the child
writes is believed until it fits the contract, and its output is thrown away unread, since it
can quote the document."""

import json
import os
import signal
import subprocess
import sys
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Self

import anyio

from fource.common import Settings
from fource.knowledge.contract import (
    RESULT_FILE,
    UNREADABLE_EXIT,
    ReaderResult,
    ReadRequest,
    UnreadableFile,
)
from fource.knowledge.kinds import Kind
from fource.knowledge.values import ReasonCode

RESULT_BYTES = 256 * 1024 * 1024
WHY_CHARS = 500  # of a child's reason: documents.reason holds 1,000
_READER = (sys.executable, "-I", "-m", "fource.knowledge.reader")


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

    answer = out / RESULT_FILE
    if process.returncode not in (0, UNREADABLE_EXIT) or not answer.is_file():
        return Crashed()
    if answer.stat().st_size > max_result_bytes:
        return Crashed()
    try:
        if process.returncode == UNREADABLE_EXIT:
            why = UnreadableFile.model_validate_json(answer.read_bytes()).unreadable
            return ChildUnreadable(why[:WHY_CHARS])
        context = {"mode": request.get("mode")}
        return Finished(ReaderResult.model_validate_json(answer.read_bytes(), context=context))
    except ValueError:  # not JSON, or outside the contract
        return Crashed()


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

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        return cls(
            max_pages=settings.knowledge_max_pages,
            parse_seconds=settings.knowledge_parse_seconds,
            scan_seconds=settings.clamav_timeout_seconds,
        )


@dataclass(frozen=True)
class Read:
    result: ReaderResult


@dataclass(frozen=True)
class Failed:
    code: ReasonCode
    reason: str  # in plain words, for whoever added the document


class Reader:
    """Reads one file in a child process."""

    def __init__(self, limits: Limits) -> None:
        self._limits = limits

    async def read(self, path: Path, kind: Kind, out: Path) -> Read | Failed:
        """`out` is an empty folder of the caller's, for the child's answer."""
        seconds, max_pages = self._limits.parse_seconds, self._limits.max_pages
        request = ReadRequest(
            mode="read",
            kind=kind,
            file=str(path),
            out=str(out),
            max_pages=max_pages,
            seconds=seconds,
        )
        match await run_child(_READER, request.model_dump(), out=out, seconds=seconds):
            case Finished(result) if len(result.pages) > max_pages:
                return Failed(ReasonCode.PAGE_LIMIT, f"The file has more than {max_pages} pages.")
            case Finished(result):
                return Read(result)
            case TimedOut():
                reason = f"Reading the file took more than {seconds} seconds."
                return Failed(ReasonCode.TIMEOUT, reason)
            case ChildUnreadable(reason):
                return Failed(ReasonCode.UNREADABLE, reason)
            case Crashed():
                return Failed(ReasonCode.UNREADABLE, "The file couldn't be read.")
