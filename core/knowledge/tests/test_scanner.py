import asyncio
import socket
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from fource.common import Settings
from fource.knowledge import (
    ClamdScanner,
    NoScanner,
    Scan,
    ScanLimit,
    ScannerUnavailable,
    ScanResult,
    open_scanner,
)

pytestmark = pytest.mark.anyio

VERSION = "ClamAV 1.5.5/27500/Mon Dec 21 09:00:00 2026"
END = bytes(4)  # the empty frame that ends a stream


class FakeClamd:
    """A clamd that answers from a script and keeps every byte it is sent. As clamd does, it
    takes one command a connection."""

    def __init__(self) -> None:
        self.replies: dict[bytes, bytes | None] = {  # None: say nothing
            b"zVERSION\0": VERSION.encode() + b"\0",
            b"zINSTREAM\0": b"stream: OK\0",
            b"zPING\0": b"PONG\0",
        }
        self.hangs_up_early = False  # answers after a file's first frame
        self.stays_open = False  # answers and then waits for the client to hang up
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
                if self.hangs_up_early:
                    break
        self.received.append(bytes(sent))
        reply = self.replies[command]
        if reply is None:
            await reader.read()  # until the client gives up
        else:
            writer.write(reply)
            if self.stays_open:
                await reader.read()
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


async def test_a_found_signature_flags_the_file(clamd: FakeClamd, tmp_path: Path) -> None:
    clamd.replies[b"zINSTREAM\0"] = b"stream: Eicar-Test-Signature FOUND\0"
    scan = await scanner_of(clamd).scan(a_file(tmp_path))
    assert scan == Scan(ScanResult.FLAGGED, "Eicar-Test-Signature", VERSION)


@pytest.mark.parametrize(
    ("reply", "raised"),
    [
        (b"stream: Heuristics.Limits.Exceeded.MaxFileSize FOUND\0", ScanLimit),
        (b"INSTREAM size limit exceeded. ERROR\0", ScanLimit),
        (b"stream: Can't allocate memory ERROR\0", ScannerUnavailable),
        (b"", ScannerUnavailable),  # hangs up without a word
        (None, ScannerUnavailable),  # silence past the timeout
    ],
    ids=["over-a-limit", "over-stream-max", "error", "closed", "silent"],
)
async def test_an_answer_that_is_no_verdict_is_an_error(
    clamd: FakeClamd, tmp_path: Path, reply: bytes | None, raised: type[Exception]
) -> None:
    clamd.replies[b"zINSTREAM\0"] = reply
    timeout = 0.2 if reply is None else 10
    with pytest.raises(raised) as error:
        await ClamdScanner("127.0.0.1", clamd.port, timeout=timeout).scan(a_file(tmp_path))
    assert "Heuristics" not in str(error.value)  # no signature name reaches a message


async def test_an_answer_with_no_end_is_given_up_at_the_cap(
    clamd: FakeClamd, tmp_path: Path
) -> None:
    clamd.replies[b"zINSTREAM\0"] = b"x" * 5000
    clamd.stays_open = True  # so only the 4 KiB cap can end the wait before the timeout
    with pytest.raises(ScannerUnavailable) as error:
        await scanner_of(clamd).scan(a_file(tmp_path))
    assert isinstance(error.value.__cause__, asyncio.LimitOverrunError)


async def test_clamds_reason_is_read_when_it_hangs_up_mid_file(
    clamd: FakeClamd, tmp_path: Path
) -> None:
    clamd.replies[b"zINSTREAM\0"] = b"INSTREAM size limit exceeded. ERROR\0"
    clamd.hangs_up_early = True
    with pytest.raises(ScanLimit):
        await scanner_of(clamd).scan(a_file(tmp_path, bytes(8 << 20)))


async def test_a_closed_port_means_the_scanner_is_unavailable(tmp_path: Path) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    scanner = ClamdScanner("127.0.0.1", port, timeout=10)
    with pytest.raises(ScannerUnavailable):
        await scanner.scan(a_file(tmp_path))
    assert not await scanner.ping()


async def test_a_file_that_cant_be_opened_is_not_blamed_on_the_scanner(
    clamd: FakeClamd, tmp_path: Path
) -> None:
    with pytest.raises(FileNotFoundError):
        await scanner_of(clamd).scan(tmp_path / "gone.bin")
    assert clamd.received == []  # nothing was asked of clamd


async def test_a_ping_is_not_held_up_by_an_address_that_refuses(clamd: FakeClamd) -> None:
    # On Windows localhost is ::1 first, which takes 2 s to refuse: all the time a ping has.
    assert await ClamdScanner("localhost", clamd.port, timeout=10).ping()


async def test_the_settings_choose_the_scanner(clamd: FakeClamd, tmp_path: Path) -> None:
    chosen = Settings.model_construct(clamav_host="127.0.0.1", clamav_port=clamd.port)
    assert await open_scanner(chosen).ping()
    none = open_scanner(Settings.model_construct(knowledge_scanner="none"))
    assert isinstance(none, NoScanner) and not await none.ping()
    assert await none.scan(a_file(tmp_path)) == Scan(ScanResult.NOT_SCANNED, None, None)
