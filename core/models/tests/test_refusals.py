import pytest

from fource.models import ModelContextExceeded, ServerKind
from fource.models.link import classify, retry_after

# The texts the servers send, as recorded in the facts (llama.cpp's server and Ollama live,
# vLLM and LM Studio from their source and bug reports).
LLAMA_CONTEXT = (
    '{"error":{"code":400,"message":"request (2702 tokens) exceeds the available context size '
    '(2048 tokens), try increasing it","type":"exceed_context_size_error","n_prompt_tokens":2702,'
    '"n_ctx":2048}}'
)
LLAMA_BATCH = (
    '{"error":{"code":500,"message":"input (531 tokens) is too large to process. increase the '
    'physical batch size (current batch size: 512)","type":"server_error"}}'
)
# The counts as JSON fields only, with no prose that gives them again.
LLAMA_FIELDS = '{"error":{"type":"exceed_context_size_error","n_prompt_tokens":2702,"n_ctx":2048}}'
LLAMA_EMBED_CONTEXT = "input (3036 tokens) is larger than the max context size (2048 tokens)"
LLAMA_LOADING = '{"error":{"message":"Loading model","type":"unavailable_error"}}'
OLLAMA_CONTEXT = (
    '{"error":"request (5252 tokens) exceeds the available context size (512 tokens), try '
    'increasing it"}'
)
VLLM_CONTEXT = (
    '{"error":{"message":"This model\'s maximum context length is 4096 tokens. However, your '
    'prompt contains 5000 input tokens.","type":"BadRequestError","code":400}}'
)
OLLAMA_NO_VISION = "Multimodal data provided, but model does not support multimodal requests."
OLLAMA_CRASH = '{"error":"an error was encountered while running the model"}'
HUGE = "request (99999999999 tokens) exceeds the available context size (8 tokens)"
ENDLESS = "request (" + "9" * 5000 + " tokens) exceeds the available context size"
LMSTUDIO_CONTEXT = (
    '{"error":{"message":"Input does not fit in context length. The input has 31430 tokens, '
    'but the context length only supports 30000 tokens."}}'
)
CODES = {
    "context": "model_context_exceeded",
    "loading": "model_unavailable",
    "pool_full": "model_unavailable",
    "busy": "model_unavailable",
    "auth": "model_unavailable",
    "not_served": "model_unsupported",
    "no_vision": "model_unsupported",
    "no_chat": "model_unsupported",
    "no_embeddings": "model_unsupported",
    "failed": "model_failed",
    "error_event": "model_failed",
}


@pytest.mark.parametrize(
    ("kind", "status", "text", "reason"),
    [
        ("llamacpp", 503, LLAMA_LOADING, "loading"),
        ("llamacpp", 400, LLAMA_CONTEXT, "context"),
        ("llamacpp", 500, LLAMA_BATCH, "context"),
        ("llamacpp", 500, "Context size has been exceeded.", "pool_full"),
        ("llamacpp", 200, "Context size has been exceeded.", "pool_full"),
        ("llamacpp", 500, "image input is not supported - hint: provide the mmproj", "no_vision"),
        ("llamacpp", 500, "the current context does not support logits computation", "no_chat"),
        ("llamacpp", 400, "model 'chat-x' not found", "not_served"),
        ("llamacpp", 500, "tools param requires --jinja flag", "failed"),
        ("llamacpp", 404, "File Not Found", "failed"),
        ("llamacpp", 401, "Invalid API Key", "auth"),
        ("ollama", 400, OLLAMA_CONTEXT, "context"),
        ("ollama", 413, '{"error":"the input length exceeds the context length"}', "context"),
        ("ollama", 413, "", "context"),  # by its status alone, with no text to go by
        ("ollama", 503, '{"error":"server busy, please try again."}', "busy"),
        ("ollama", 404, '{"error":"model \'chat-x\' not found"}', "not_served"),
        ("ollama", 400, '{"error":"\\"embed-x\\" does not support chat"}', "no_chat"),
        ("ollama", 400, OLLAMA_NO_VISION, "no_vision"),
        ("ollama", 501, "This server does not support embeddings.", "no_embeddings"),
        ("ollama", 403, "", "auth"),
        ("ollama", 200, OLLAMA_CRASH, "error_event"),
        ("vllm", 400, VLLM_CONTEXT, "context"),
        ("vllm", 404, "The model `chat-x` does not exist.", "not_served"),
        ("vllm", 429, "", "busy"),
        ("lmstudio", 200, LMSTUDIO_CONTEXT, "context"),
        ("lmstudio", 400, "Context size has been exceeded", "context"),
        ("lmstudio", 200, '{"error":{"message":"Model crashed"}}', "error_event"),
        ("lmstudio", 404, "", "not_served"),
        ("generic", 404, "", "not_served"),
        ("generic", 501, "", "failed"),
        ("generic", 502, "Bad Gateway", "failed"),
    ],
)
def test_a_refusal_is_classed_by_its_status_and_text_never_copied(
    kind: ServerKind, status: int, text: str, reason: str
) -> None:
    error = classify(status, text, kind=kind)
    assert (error.code, error.reason) == (CODES[reason], reason)
    assert not text or text not in error.message


@pytest.mark.parametrize(
    ("kind", "text", "counts"),
    [
        ("llamacpp", LLAMA_CONTEXT, (2702, 2048)),
        ("llamacpp", LLAMA_BATCH, (531, None)),
        ("llamacpp", LLAMA_FIELDS, (2702, 2048)),
        ("llamacpp", LLAMA_EMBED_CONTEXT, (3036, 2048)),
        ("ollama", OLLAMA_CONTEXT, (5252, 512)),
        ("vllm", VLLM_CONTEXT, (5000, 4096)),
        ("lmstudio", LMSTUDIO_CONTEXT, (31430, 30000)),
        ("generic", HUGE, (None, 8)),
        ("generic", ENDLESS, (None, None)),
    ],
)
def test_the_counts_a_context_refusal_gives_are_kept(
    kind: ServerKind, text: str, counts: tuple[int | None, int | None]
) -> None:
    error = classify(400, text, kind=kind)
    assert isinstance(error, ModelContextExceeded)
    assert (error.prompt_tokens, error.context_tokens) == counts


def test_a_501_to_an_embedding_request_means_the_model_gives_none() -> None:
    error = classify(501, '{"error":{"type":"not_supported_error"}}', kind="llamacpp", embed=True)
    assert (error.code, error.reason) == ("model_unsupported", "no_embeddings")


@pytest.mark.parametrize(
    ("value", "seconds"),
    [("2", 2.0), ("5", 5.0), ("0", 0.0), ("7", None), ("1.5", None), ("٣", None), (None, None)],
)
def test_a_retry_after_is_honoured_only_as_up_to_5_ascii_digits(
    value: str | None, seconds: float | None
) -> None:
    assert retry_after(value) == seconds
