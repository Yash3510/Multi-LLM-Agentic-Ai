from collections.abc import AsyncIterator

import pytest

from fource.models import ModelFailed
from fource.models.streams import Event, ThinkSplitter, lines, ndjson_objects, sse_events

pytestmark = pytest.mark.anyio


async def body(*chunks: bytes) -> AsyncIterator[bytes]:
    for chunk in chunks:
        yield chunk


async def events(*chunks: bytes) -> list[Event | None]:
    return [event async for event in sse_events(lines(body(*chunks)))]


async def test_an_event_whose_data_spans_lines_is_joined_with_newlines() -> None:
    assert await events(b'data: {"a":\ndata:  1}\n\n') == [Event('{"a":\n 1}')]


async def test_lf_crlf_and_cr_all_end_a_line_even_split_between_reads() -> None:
    sent = (b"data: one\r", b"\n\r\ndata: two\r\rdata: three\n\n")
    assert await events(*sent) == [Event("one"), Event("two"), Event("three")]
    # read as two line ends, the split CRLF would be a blank line and end the event early
    assert await events(b"data: a\r", b"\ndata: b\n\n") == [Event("a\nb")]


async def test_a_comment_is_no_event_and_no_data() -> None:
    sent = b": keep-alive\n\ndata: one\n: ping\ndata: two\n\n"
    assert await events(sent) == [None, None, Event("one\ntwo")]


async def test_an_error_event_and_a_last_event_without_its_blank_line() -> None:
    sent = b'event: error\ndata: {"error": "no"}\n\nid: 7\ndata: [DONE]'
    assert await events(sent) == [Event('{"error": "no"}', error=True), Event("[DONE]")]


async def test_a_line_or_an_answer_over_its_cap_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("fource.models.streams.MAX_LINE_BYTES", 100)
    with pytest.raises(ModelFailed) as long_line:
        await events(b"data: " + b"x" * 200 + b"\n\n")
    with pytest.raises(ModelFailed) as unended_line:  # refused before any line end arrives
        await events(b"data: " + b"x" * 200)
    monkeypatch.setattr("fource.models.streams.MAX_ANSWER_BYTES", 1000)
    with pytest.raises(ModelFailed) as long_answer:
        await events(*[b"data: x\n\n"] * 200)
    for refused in (long_line, unended_line, long_answer):
        assert refused.value.reason == "too_large"


async def test_ndjson_is_one_object_per_line() -> None:
    sent = body(b'{"a": 1}\n\n{"b"', b": 2}\n")
    assert [item async for item in ndjson_objects(lines(sent))] == [{"a": 1}, {"b": 2}]
    pair = body(b'{"a": "\\ud83d\\ude00"}\n')  # both halves are one character
    assert [item async for item in ndjson_objects(lines(pair))] == [{"a": "\U0001f600"}]


@pytest.mark.parametrize(
    "line",
    [
        b"[1, 2]\n",
        b"not json\n",
        b'{"a": NaN}\n',
        b"[" * 10_000,
        b'{"a": ["\\ud83d"]}\n',  # half a surrogate pair: no UTF-8 text can hold it
        b'{"\\udc00": 1}\n',
    ],
)
async def test_a_line_that_is_not_a_json_object_is_unreadable(line: bytes) -> None:
    with pytest.raises(ModelFailed) as refused:
        [item async for item in ndjson_objects(lines(body(line)))]
    assert refused.value.reason == "unreadable"


def split(pieces: list[str], *, hold: bool = False) -> tuple[str, str, bool]:
    splitter = ThinkSplitter(hold=hold)
    text, thinking = "", ""
    for piece in pieces:
        more_text, more_thinking = splitter.feed(piece)
        text, thinking = text + more_text, thinking + more_thinking
    more_text, more_thinking = splitter.finish()
    return text + more_text, thinking + more_thinking, splitter.late_close


def test_a_leading_block_of_thinking_is_taken_out() -> None:
    assert split(["\n<think>\nLet me see.\n</think>\n\nIt is 4."]) == (
        "It is 4.",
        "\nLet me see.\n",
        False,
    )


def test_tags_split_across_pieces_are_found() -> None:
    answer = "<think>Let me see.</think>It is 4."
    assert split(list(answer)) == ("It is 4.", "Let me see.", False)


def test_an_unclosed_block_is_all_thinking_and_a_later_one_is_left_alone() -> None:
    assert split(["<think>Still thin", "king"]) == ("", "Still thinking", False)
    later = "Use <think> and </think> as tags."
    assert split([later]) == (later, "", False)


def test_a_block_the_template_opened_is_taken_out_only_when_held() -> None:
    pieces = ["Let me see.", "</th", "ink>\n\nIt is 4."]
    assert split(pieces, hold=True) == ("It is 4.", "Let me see.", True)
    assert split(pieces) == ("Let me see.</think>\n\nIt is 4.", "", True)
    assert split(["It is 4."], hold=True) == ("It is 4.", "", False)


def test_what_the_first_tag_settled_holds_in_later_pieces() -> None:
    pieces = ["Use <think> and ", "</think> as tags."]
    assert split(pieces, hold=True) == ("Use <think> and </think> as tags.", "", False)
    pieces = ["<think>a</think>Use ", "</think> here"]
    assert split(pieces, hold=True) == ("Use </think> here", "a", False)


@pytest.mark.parametrize("pieces", [["<think>"], ["  <thi", "nk>"]])
@pytest.mark.parametrize("hold", [False, True])
def test_an_answer_cut_right_after_the_opening_tag_is_all_thinking(
    pieces: list[str], hold: bool
) -> None:
    assert split(pieces, hold=hold) == ("", "", False)
