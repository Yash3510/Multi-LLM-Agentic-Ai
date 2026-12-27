from pathlib import Path

import pytest

from fource.knowledge import Failed, Kind, Limits, Read, Reader, ReasonCode

pytestmark = pytest.mark.anyio

LONG_CELL = "x" * 200_000  # past the csv module's own limit for one cell
FILES: dict[Kind, tuple[str, list[tuple[str, str]]]] = {
    "txt": (
        "\ufeffFirst line\r\nsecond line\r\n\r\n  \r\nThird, at 21 \N{DEGREE SIGN}C\r\n",
        [("text", "First line\nsecond line"), ("text", "Third, at 21 \N{DEGREE SIGN}C")],
    ),
    "md": (
        "# Title\nIntro\n## Part two ##\n\n```\n# not a heading\n```\n#tag in C#\n### About C#\n",
        [
            ("heading", "Title"),
            ("text", "Intro"),
            ("heading", "Part two"),
            ("text", "```\n# not a heading\n```\n#tag in C#"),
            ("heading", "About C#"),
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
    return await Reader(Limits(max_pages=2000, parse_seconds=600)).read(path, kind, folder)


@pytest.mark.parametrize("kind", list(FILES))
async def test_a_text_file_becomes_one_page_of_blocks(tmp_path: Path, kind: Kind) -> None:
    content, blocks = FILES[kind]
    outcome = await read(tmp_path, kind, content.encode())
    assert isinstance(outcome, Read), outcome
    [page] = outcome.result.pages
    assert (page.number, page.textless) == (1, False)
    assert [(block.kind, block.text) for block in page.blocks] == blocks


# A NUL past the head the upload looked at is still refused: the database takes none.
@pytest.mark.parametrize("content", [b"caf\xe9 au lait", b"x" * 70_000 + b"\0"])
async def test_what_is_not_utf8_text_is_unreadable(tmp_path: Path, content: bytes) -> None:
    outcome = await read(tmp_path, "txt", content)
    assert outcome == Failed(ReasonCode.UNREADABLE, "The file is not UTF-8 text.")
