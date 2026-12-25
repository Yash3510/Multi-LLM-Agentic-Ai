"""The OpenAI-compatible API (design D18, D32-D35): llama.cpp's server, vLLM, LM Studio, Bionic
and any other server that speaks it. Each request is built from its kind's profile; every answer
is read as a stream of server-sent events, whose end decides whether it succeeded."""

import base64

from fource.models.profiles import Profile, settings, thinking_off
from fource.models.streams import JsonObject
from fource.models.types import ChatRequest, Message, ModelInfo


def _content(message: Message) -> object:
    """Text, or content parts with each image as a data URL: never a URL a server would fetch."""
    if not message.images:
        return message.text
    parts: list[object] = [{"type": "text", "text": message.text}] if message.text else []
    for image in message.images:
        data = base64.b64encode(image.data).decode("ascii")
        url = f"data:{image.media_type};base64,{data}"
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts


def chat_body(
    request: ChatRequest, info: ModelInfo, profile: Profile
) -> tuple[JsonObject, tuple[str, ...]]:
    """The request as `profile`'s server takes it, and the settings it can't apply. Always a
    stream that ends with the usage, so `complete` and `stream` read alike (design D18, D34);
    always `max_tokens`, never `max_completion_tokens`, which some servers ignore (D32)."""
    sampling, unapplied = settings(request, profile)
    switch, stuck = thinking_off(request, info, profile)
    body: JsonObject = {
        "model": request.model,
        "messages": [{"role": m.role, "content": _content(m)} for m in request.messages],
        "max_tokens": request.max_tokens,
        **sampling,
        **switch,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    return body, unapplied + (("thinking",) if stuck else ())
