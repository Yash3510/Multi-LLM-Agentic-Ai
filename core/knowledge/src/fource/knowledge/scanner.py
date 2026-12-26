"""Malware scanning: a client for the two clamd commands a scan needs (ADR-0049)."""

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import anyio

from fource.knowledge.values import ScanResult

FRAME_BYTES = 64 * 1024
REPLY_BYTES = 4096  # longer than any answer clamd has for one file
CONNECT_SECONDS = 5.0


@dataclass(frozen=True)
class Scan:
    result: ScanResult
    signature: str | None  # what was found, for an administrator only
    version: str | None  # clamd's engine and signature database


class Scanner(Protocol):
    name: str

    async def scan(self, path: Path) -> Scan: ...


class ClamdScanner:
    """Sends one command a connection, since clamd closes it after answering."""

    name = "clamav"

    def __init__(self, host: str, port: int, *, timeout: float) -> None:
        self._host, self._port, self._timeout = host, port, timeout

    async def scan(self, path: Path) -> Scan:
        """The version and the scan together within `timeout`."""
        async with asyncio.timeout(self._timeout):
            version = await self._ask(b"zVERSION\0")
            reply = await self._ask(b"zINSTREAM\0", path)
        if reply != "stream: OK":
            raise ValueError(reply)
        return Scan(ScanResult.CLEAN, None, version)

    async def _ask(self, command: bytes, path: Path | None = None) -> str:
        """clamd's answer to a command, up to the NUL that ends it. INSTREAM's file follows in
        frames of a 4-byte length and that many bytes, ended by an empty one."""
        async with asyncio.timeout(CONNECT_SECONDS):
            reader, writer = await asyncio.open_connection(
                self._host, self._port, limit=REPLY_BYTES
            )
        try:
            writer.write(command)
            if path is not None:
                async with await anyio.open_file(path, "rb") as file:
                    while chunk := await file.read(FRAME_BYTES):
                        writer.write(len(chunk).to_bytes(4) + chunk)
                        await writer.drain()
                writer.write(bytes(4))
            await writer.drain()
            return (await reader.readuntil(b"\0"))[:-1].decode(errors="replace")
        finally:
            writer.close()
