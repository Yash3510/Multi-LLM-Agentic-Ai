import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from fource.knowledge import ClamdScanner, Scan, ScanResult

pytestmark = pytest.mark.anyio

VERSION = "ClamAV 1.5.5/27500/Mon Dec 21 09:00:00 2026"
END = bytes(4)  # the empty frame that ends a stream


class FakeClamd:
    """A clamd that answers from a script and keeps every byte it is sent. As clamd does, it
    takes one command a connection."""

    def __init__(self) -> None:
        self.replies: dict[bytes, bytes] = {
            b"zVERSION\0": VERSION.encode() + b"\0",
            b"zINSTREAM\0": b"stream: OK\0",
        }
        self.received: list[bytes] = []
        self.port = 0

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        command = await reader.readuntil(b"\0")
        sent = bytearray(command)
        if command == b"zINSTREAM\0":
            size = b""
            while size != END:
                size = await reader.readexactly(4)
                sent += size + await reader.readexactly(int.from_bytes(size))
        self.received.append(bytes(sent))
        writer.write(self.replies[command])
        writer.close()


@pytest.fixture
async def clamd() -> AsyncIterator[FakeClamd]:
    fake = FakeClamd()
    async with await asyncio.start_server(fake.serve, "127.0.0.1", 0) as server:
        fake.port = server.sockets[0].getsockname()[1]
        yield fake


def scanner_of(clamd: FakeClamd) -> ClamdScanner:
    return ClamdScanner("127.0.0.1", clamd.port, timeout=10)


def a_file(tmp_path: Path, data: bytes = b"a page of text") -> Path:
    path = tmp_path / "upload.bin"
    path.write_bytes(data)
    return path


async def test_a_file_goes_in_frames_and_ends_with_the_terminator(
    clamd: FakeClamd, tmp_path: Path
) -> None:
    data = bytes(range(256)) * 600  # 150 KiB: two whole frames of 64 KiB and part of a third
    await scanner_of(clamd).scan(a_file(tmp_path, data))
    chunks = [data[start : start + 65536] for start in range(0, len(data), 65536)]
    frames = b"".join(len(chunk).to_bytes(4) + chunk for chunk in chunks)
    assert clamd.received[-1] == b"zINSTREAM\0" + frames + END


async def test_ok_is_clean_and_the_version_is_kept(clamd: FakeClamd, tmp_path: Path) -> None:
    scan = await scanner_of(clamd).scan(a_file(tmp_path))
    assert scan == Scan(ScanResult.CLEAN, None, VERSION)
    assert clamd.received[0] == b"zVERSION\0"
