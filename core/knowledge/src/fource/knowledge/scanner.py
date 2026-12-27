"""Malware scanning: a client for the clamd commands 4CE needs, and no scanner at all
(ADR-0049). No message here holds what clamd found: a signature's name is for administrators."""

import asyncio
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import anyio

from fource.common import Settings
from fource.knowledge.errors import ScanLimit, ScannerUnavailable
from fource.knowledge.values import ScanResult

FRAME_BYTES = 64 * 1024
REPLY_BYTES = 4096  # longer than any answer clamd has for one file
CONNECT_SECONDS = 5.0
NEXT_ADDRESS_SECONDS = 0.25  # then a host's next address is tried as well
PING_SECONDS = 2.0
# A refused or lost connection, a timeout, a close without an answer and an answer with no end.
_NO_ANSWER = (OSError, EOFError, asyncio.LimitOverrunError)


@dataclass(frozen=True)
class Scan:
    result: ScanResult
    signature: str | None  # what was found, for an administrator only
    version: str | None  # clamd's engine and signature database


class Scanner(Protocol):
    name: str

    async def scan(self, path: Path) -> Scan: ...

    async def ping(self) -> bool: ...


class ClamdScanner:
    """Sends one command a connection, since clamd closes it after answering."""

    name = "clamav"

    def __init__(self, host: str, port: int, *, timeout: float) -> None:
        self._host, self._port, self._timeout = host, port, timeout

    async def scan(self, path: Path) -> Scan:
        """The version and the scan together within `timeout`. The file is opened first, so
        one that can't be raises its own OSError and isn't blamed on the scanner."""
        async with await anyio.open_file(path, "rb") as file:
            try:
                async with asyncio.timeout(self._timeout):
                    version = await self._ask(b"zVERSION\0")
                    reply = await self._ask(b"zINSTREAM\0", file)
            except _NO_ANSWER as error:
                raise ScannerUnavailable("The malware scanner gave no answer.") from error
        return _verdict(reply, version)

    async def ping(self) -> bool:
        try:
            async with asyncio.timeout(PING_SECONDS):
                return await self._ask(b"zPING\0") == "PONG"
        except _NO_ANSWER:
            return False

    async def _ask(self, command: bytes, file: anyio.AsyncFile[bytes] | None = None) -> str:
        """clamd's answer to a command, up to the NUL that ends it. INSTREAM's file follows in
        frames of a 4-byte length and that many bytes, ended by an empty one."""
        async with asyncio.timeout(CONNECT_SECONDS):
            reader, writer = await asyncio.open_connection(
                self._host,
                self._port,
                limit=REPLY_BYTES,
                happy_eyeballs_delay=NEXT_ADDRESS_SECONDS,
            )
        # Read while sending: clamd refuses a file part way through, and a write that fails
        # first would lose its reason.
        answer = asyncio.create_task(reader.readuntil(b"\0"))
        try:
            with suppress(ConnectionError):  # what clamd said, or didn't, is in the answer
                writer.write(command)
                if file is not None:
                    while chunk := await file.read(FRAME_BYTES):
                        writer.write(len(chunk).to_bytes(4) + chunk)
                        await writer.drain()
                    writer.write(bytes(4))
                await writer.drain()
            return (await answer)[:-1].decode(errors="replace")
        finally:
            answer.cancel()
            writer.close()


class NoScanner:
    """FOURCE_KNOWLEDGE_SCANNER=none: nothing is scanned, and the document says so."""

    name = "none"

    async def scan(self, path: Path) -> Scan:
        return Scan(ScanResult.NOT_SCANNED, None, None)

    async def ping(self) -> bool:
        return False


def _verdict(reply: str, version: str) -> Scan:
    over_limits = reply.startswith("stream: Heuristics.Limits.Exceeded")
    if over_limits or reply == "INSTREAM size limit exceeded. ERROR":
        raise ScanLimit("The file is too large or too deeply nested to be scanned whole.")
    if reply == "stream: OK":
        return Scan(ScanResult.CLEAN, None, version)
    if reply.startswith("stream: ") and reply.endswith(" FOUND"):
        signature = reply.removeprefix("stream: ").removesuffix(" FOUND")
        return Scan(ScanResult.FLAGGED, signature, version)
    raise ScannerUnavailable("The malware scanner couldn't scan the file.")


def open_scanner(settings: Settings) -> Scanner:
    """The scanner FOURCE_KNOWLEDGE_SCANNER names. Nothing connects until it is asked."""
    if settings.knowledge_scanner == "none":
        return NoScanner()
    return ClamdScanner(
        settings.clamav_host, settings.clamav_port, timeout=settings.clamav_timeout_seconds
    )
