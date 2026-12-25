from fource.models import (
    ChatResult,
    EmbedRequest,
    EmbedResult,
    Image,
    Message,
    ModelInfo,
    StreamChunk,
    Usage,
)

PROMPT = "a private prompt"
ANSWER = "a private answer"
PNG = b"\x89PNG\r\n\x1a\n-private-pixels"


def test_no_request_or_result_shows_its_content_in_a_repr() -> None:
    usage = Usage(12, 3, reported=True)
    shown = " ".join(
        repr(value)
        for value in (
            Message("user", PROMPT, (Image("image/png", PNG),)),
            ChatResult("lab/chat-model-1", ANSWER, "private thinking", "stop", usage),
            StreamChunk(ANSWER, "private thinking"),
            EmbedRequest("embed-model", (PROMPT,)),
            EmbedResult("embed-model", ((0.123456, -2.5),), usage),
            ModelInfo("embed-model", context_tokens=512),
        )
    )
    for private in (PROMPT, ANSWER, "private-pixels", "0.123456", "private thi"):
        assert private not in shown
    assert "lab/chat-model-1" in shown and "embed-model" in shown  # ids are not content
