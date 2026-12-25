# fource-models

The model gateway: what is to be the one way 4CE calls a model (master plan §7.6), through the configured model server: llama.cpp's server, Ollama, vLLM, LM Studio, Bionic, or any other OpenAI-compatible server. So far it holds only what a caller asks a model: nothing in it connects to a server or calls a model yet.

**Owner:** R1 · **Decisions:** [ADR-0045](../../docs/adr/0045-model-gateway.md)

## Public API

| Name | What it is |
| --- | --- |
| `Message(role, text, images=())`, `Image(media_type, data)` | One turn of a chat: `system`, `user` or `assistant` (`Role`), with text or images (images on `user` messages only). An image is PNG, JPEG, WebP or GIF, 1 byte to 20 MiB, and its first bytes must match its type |
| `ChatRequest(model, messages, max_tokens, *, temperature, top_p, top_k, min_p, repetition_penalty, seed, stop, allow_thinking)` | A chat of at least one message. `max_tokens` is required (1 to 2³¹−1); every other setting may be left unset, and one that servers would treat differently is refused when the request is built: temperature 0 to 2, top-p above 0 up to 1, top-k 1 to 2³¹−1, min-p 0 to 1, the repetition penalty above 0 up to 2, the seed 0 to 2³¹−1, up to 4 non-empty stop strings. `allow_thinking=False` marks a request whose model should not think |
| `EmbedRequest(model, texts)` | 1 to 2048 texts to embed, none empty or blank |
| `looks_like_a_path(model)` | Whether a model id is a file path (as llama.cpp's server names a model started without `--alias`); a request refuses such an id, so no path reaches an entry or a log |

A model id is 1 to 200 printable characters with no space at either end. Every check raises `ValueError` with a fixed message. The reprs of requests, messages and images leave out text, images and stop strings, so a request printed into a log carries no content.

## Tests

```
uv run pytest core/models
```

No test calls a real model.
