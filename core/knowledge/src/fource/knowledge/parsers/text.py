"""Plain text, Markdown and CSV, each read as one page of blocks. Such a page has no size, and
it is never `textless`: there is no picture in it to read instead."""

import csv
import io
import re
from collections.abc import Iterable
from itertools import groupby
from pathlib import Path

from fource.knowledge.contract import Block, Page
from fource.knowledge.parsers import Unreadable

NOT_TEXT = "The file is not UTF-8 text."
_HEADING = re.compile(r" {0,3}#{1,6}(?:[ \t]+|$)")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")


def read_txt(path: Path, max_pages: int) -> list[Page]:
    return _one_page(_paragraphs(_text(path).split("\n")))


def read_md(path: Path, max_pages: int) -> list[Page]:
    """`#` headings become heading blocks, except inside fenced code; the rest is paragraphs."""
    blocks: list[Block] = []
    lines: list[str] = []  # since the last heading
    fence: str | None = None
    for line in _text(path).split("\n"):
        heading = _HEADING.match(line) if fence is None else None
        if heading:
            blocks += _paragraphs(lines)
            lines = []
            title = line[heading.end() :].strip()
            unclosed = title.rstrip("#")
            if not unclosed or unclosed[-1] in " \t":  # "## Title ##"
                title = unclosed.strip()
            if title:
                blocks.append(Block(kind="heading", text=title, bbox=None))
            continue
        if marker := _FENCE.match(line):
            bare = line.strip()
            if fence is None:
                # Backticks again on a backtick line are inline code, not a fence (CommonMark 4.5).
                if marker[1][0] == "~" or "`" not in line[marker.end() :]:
                    fence = marker[1]
            elif bare.startswith(fence) and not bare.strip(fence[0]):
                fence = None
        lines.append(line)
    return _one_page(blocks + _paragraphs(lines))


def read_csv(path: Path, max_pages: int) -> list[Page]:
    """Each row with something in it is one block, its cells apart by tabs."""
    csv.field_size_limit(2**31 - 1)  # a long cell is no fault: the file's size is capped
    rows = csv.reader(io.StringIO(_text(path)))
    return _one_page(
        [
            Block(kind="row", text="\t".join(row), bbox=None)
            for row in rows
            if any(cell.strip() for cell in row)
        ]
    )


def _text(path: Path) -> str:
    """The whole file, its line ends made `\\n`. The upload looked only at its start."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise Unreadable(NOT_TEXT) from error
    if "\0" in text:  # PostgreSQL takes no NUL in text
        raise Unreadable(NOT_TEXT)
    return text


def _paragraphs(lines: Iterable[str]) -> list[Block]:
    """The runs of lines between blank ones."""
    runs = groupby(lines, key=lambda line: not line.strip())
    return [
        Block(kind="text", text="\n".join(run).strip(), bbox=None)
        for blank, run in runs
        if not blank
    ]


def _one_page(blocks: list[Block]) -> list[Page]:
    return [Page(number=1, width=0, height=0, blocks=blocks, textless=False, image=None)]
