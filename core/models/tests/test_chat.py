import hashlib
import json

from fource.models import ChatRequest, Message, chat_inputs

PROMPT = "a private prompt"
REQUEST = ChatRequest(model="chat-model", messages=(Message("user", PROMPT),), max_tokens=64)


def test_the_request_hash_covers_what_was_set_and_nothing_else() -> None:
    plain = ChatRequest(model="chat-model", messages=(Message("user", PROMPT),), max_tokens=64)
    assert chat_inputs(plain) == chat_inputs(REQUEST)
    form: dict[str, object] = {
        "model": "chat-model",
        "messages": [{"role": "user", "text": PROMPT, "images": []}],
        "max_tokens": 64,
        "allow_thinking": True,
    }
    canonical = json.dumps(form, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert chat_inputs(plain) == hashlib.sha256(canonical.encode()).hexdigest()
    warmer = ChatRequest(
        model="chat-model", messages=plain.messages, max_tokens=64, temperature=0.5
    )
    assert chat_inputs(warmer) != chat_inputs(plain)
