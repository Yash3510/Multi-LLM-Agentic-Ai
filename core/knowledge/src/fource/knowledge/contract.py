"""What goes to a reading child and what comes back (ADR-0049). The child parses an untrusted
file, so its answer is checked here before anything believes it.

One JSON request arrives on the child's stdin. It answers with `result.json` in the request's
`out` folder and exit code 0, or says there why it can't read the file and exits with
`UNREADABLE_EXIT`. Any other exit is a crash."""

from itertools import pairwise
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from fource.knowledge.kinds import Kind

RESULT_FILE = "result.json"
UNREADABLE_EXIT = 3

# A bare name inside `out`: no separator, no drive letter and no "..".
_FileName = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*$")]
_Size = Annotated[float, Field(ge=0)]
# What the tables can hold: PostgreSQL takes no NUL in text.
_NO_NUL = r"^[^\x00]*$"
_Text = Annotated[str, Field(pattern=_NO_NUL)]
_ReaderName = Annotated[str, Field(max_length=64, pattern=_NO_NUL)]
_LAST_PAGE = 100_001  # one past FOURCE_KNOWLEDGE_MAX_PAGES at its highest, to say there are more


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Block(_Strict):
    kind: Literal["text", "heading", "row", "ocr"]
    text: _Text
    bbox: tuple[float, float, float, float] | None  # where on the page; None without pages


class Page(_Strict):
    number: int = Field(ge=1, le=_LAST_PAGE)
    width: _Size
    height: _Size
    blocks: list[Block]
    textless: bool  # nothing readable on the page: a picture of it has to be read instead
    image: _FileName | None  # that picture, when rendering

    @field_validator("number", mode="before")
    @classmethod
    def _whole(cls, number: object) -> object:
        # To the schema 1.0 is an integer too, and a reader written to it may send that.
        return int(number) if isinstance(number, float) and number.is_integer() else number

    @field_validator("image")
    @classmethod
    def _only_when_rendering(cls, image: str | None, info: ValidationInfo) -> str | None:
        if image is not None and info.context != {"mode": "render"}:
            raise ValueError("only a render result has images")
        return image


class ReaderResult(_Strict):
    reader: _ReaderName
    version: _ReaderName
    pages: list[Page]

    @field_validator("pages")
    @classmethod
    def _in_order(cls, pages: list[Page]) -> list[Page]:
        if any(page.number >= following.number for page, following in pairwise(pages)):
            raise ValueError("page numbers rise, each given once")
        return pages


class ReadRequest(_Strict):
    mode: Literal["read"]
    kind: Kind
    file: str
    out: str
    max_pages: int
    seconds: int  # the child's own CPU limit, where the system has one


class RenderRequest(_Strict):
    mode: Literal["render"]
    kind: Literal["pdf"]
    file: str
    out: str
    pages: list[Annotated[int, Field(ge=1)]] = Field(min_length=1, max_length=5)
    max_side_px: int = Field(ge=1)  # each picture's longer side
    seconds: int


Request = Annotated[ReadRequest | RenderRequest, Field(discriminator="mode")]


class UnreadableFile(_Strict):
    unreadable: str  # why, in plain words, never quoting the file
