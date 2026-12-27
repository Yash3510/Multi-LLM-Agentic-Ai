import sys
from pathlib import Path

import anyio
import pytest

from fource.knowledge import (
    Crashed,
    Failed,
    Finished,
    Kind,
    Limits,
    Read,
    Reader,
    ReasonCode,
    TimedOut,
    run_child,
)

pytestmark = pytest.mark.anyio

LONG_CELL = "x" * 200_000  # past the csv module's own limit for one cell
FILES: dict[Kind, tuple[str, list[tuple[str, str]]]] = {
    "txt": (
        "\ufeffFirst line\r\nsecond line\r\n\r\n  \r\nThird, at 21 \N{DEGREE SIGN}C\r\n",
        [("text", "First line\nsecond line"), ("text", "Third, at 21 \N{DEGREE SIGN}C")],
    ),
    "md": (
        "# Title\nIntro\n## Part two ##\n\n```\n# not a heading\n```\n#tag in C#\n### About C#\n"
        "```x``` is inline code\n# After it\n~~~ `tildes` may\n# not a heading\n~~~\n",
        [
            ("heading", "Title"),
            ("text", "Intro"),
            ("heading", "Part two"),
            ("text", "```\n# not a heading\n```\n#tag in C#"),
            ("heading", "About C#"),
            ("text", "```x``` is inline code"),
            ("heading", "After it"),
            ("text", "~~~ `tildes` may\n# not a heading\n~~~"),
        ],
    ),
    "csv": (
        f'name,note\r\nbolt,"two\r\nlines"\r\n,\r\n\r\nnut,{LONG_CELL}\r\n',
        [("row", "name\tnote"), ("row", "bolt\ttwo\nlines"), ("row", f"nut\t{LONG_CELL}")],
    ),
}


async def read(folder: Path, kind: Kind, content: bytes) -> Read | Failed:
    path = folder / f"notes.{kind}"
    path.write_bytes(content)
    return await Reader(Limits(max_pages=2000, parse_seconds=600, scan_seconds=120)).read(
        path, kind, folder
    )


@pytest.mark.parametrize("kind", list(FILES))
async def test_a_text_file_becomes_one_page_of_blocks(tmp_path: Path, kind: Kind) -> None:
    content, blocks = FILES[kind]
    outcome = await read(tmp_path, kind, content.encode())
    assert isinstance(outcome, Read), outcome
    [page] = outcome.result.pages
    assert (page.number, page.textless) == (1, False)
    assert [(block.kind, block.text) for block in page.blocks] == blocks


# A NUL past the head the upload looked at is still refused: the database takes none.
@pytest.mark.parametrize(
    "content", [b"caf\xe9 au lait", b"x" * 70_000 + b"\0"], ids=["latin-1", "nul-past-the-head"]
)
async def test_what_is_not_utf8_text_is_unreadable(tmp_path: Path, content: bytes) -> None:
    outcome = await read(tmp_path, "txt", content)
    assert outcome == Failed(ReasonCode.UNREADABLE, "The file is not UTF-8 text.")


async def test_a_child_past_its_deadline_is_killed(tmp_path: Path) -> None:
    sleeper = Path(__file__).parent / "fixtures" / "sleeper.py"
    argv = [sys.executable, "-I", str(sleeper)]
    outcome = await run_child(argv, {"out": str(tmp_path)}, out=tmp_path, seconds=2)
    assert outcome == TimedOut()
    assert (tmp_path / "started").exists()
    await anyio.sleep(2)  # both would have left their files by now
    assert not (tmp_path / "child-survived").exists()
    if sys.platform != "win32":  # Windows ends only the child itself
        assert not (tmp_path / "grandchild-survived").exists()


async def test_a_result_over_the_cap_is_refused(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("Notes", encoding="utf-8")
    argv = [sys.executable, "-I", "-m", "fource.knowledge.reader"]
    request = {"mode": "read", "kind": "txt", "file": str(tmp_path / "notes.txt")}
    request |= {"out": str(tmp_path), "max_pages": 1, "seconds": 60}
    outcome = await run_child(argv, request, out=tmp_path, seconds=60)
    assert isinstance(outcome, Finished), outcome
    outcome = await run_child(argv, request, out=tmp_path, seconds=60, max_result_bytes=10)
    assert outcome == Crashed()


@pytest.mark.parametrize(
    ("name", "limits", "code"),
    [
        (
            "missing.txt",
            Limits(max_pages=1, parse_seconds=60, scan_seconds=90),
            ReasonCode.UNREADABLE,
        ),  # a crash
        (
            "notes.txt",
            Limits(max_pages=0, parse_seconds=60, scan_seconds=90),
            ReasonCode.PAGE_LIMIT,
        ),
        ("notes.txt", Limits(max_pages=1, parse_seconds=0, scan_seconds=90), ReasonCode.TIMEOUT),
    ],
)
async def test_what_stops_a_read_is_a_reason_code(
    tmp_path: Path, name: str, limits: Limits, code: ReasonCode
) -> None:
    (tmp_path / "notes.txt").write_text("Notes", encoding="utf-8")
    outcome = await Reader(limits).read(tmp_path / name, "txt", tmp_path)
    assert isinstance(outcome, Failed), outcome
    assert outcome.code == code and outcome.reason
