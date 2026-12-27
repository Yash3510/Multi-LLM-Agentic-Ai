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

import anyio

from fource.knowledge.contract import RESULT_FILE, UNREADABLE_EXIT, ReaderResult, UnreadableFile

RESULT_BYTES = 256 * 1024 * 1024
WHY_CHARS = 500  # of a child's reason: documents.reason holds 1,000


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
