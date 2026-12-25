# fource-models

The model gateway: what is to be the one way 4CE calls a model (master plan §7.6), through the configured model server: llama.cpp's server, Ollama, vLLM, LM Studio, Bionic, or any other OpenAI-compatible server. So far it holds the types (what a caller asks a model, what a call is to give back and the errors it can end with) and, not public, the readers of a server's answer and of its refusals. Nothing in it connects to a server or calls a model yet, so no call returns a result or ends with one of these errors.

**Owner:** R1 · **Decisions:** [ADR-0045](../../docs/adr/0045-model-gateway.md)

## Public API

| Name | What it is |
| --- | --- |
| `Message(role, text, images=())`, `Image(media_type, data)` | One turn of a chat: `system`, `user` or `assistant` (`Role`), with text or images (images on `user` messages only). An image is PNG, JPEG, WebP or GIF, 1 byte to 20 MiB, and its first bytes must match its type |
| `ChatRequest(model, messages, max_tokens, *, temperature, top_p, top_k, min_p, repetition_penalty, seed, stop, allow_thinking)` | A chat of at least one message. `max_tokens` is required (1 to 2³¹−1); every other setting may be left unset, and one that servers would treat differently is refused when the request is built: temperature 0 to 2, top-p above 0 up to 1, top-k 1 to 2³¹−1, min-p 0 to 1, the repetition penalty above 0 up to 2, the seed 0 to 2³¹−1, up to 4 non-empty stop strings. `allow_thinking=False` marks a request whose model should not think |
| `EmbedRequest(model, texts)` | 1 to 2048 texts to embed, none empty or blank |
| `ChatResult(model, text, thinking, finish_reason, usage, unapplied)` | A chat's answer. `model` is the requested id (servers echo it unreliably); `text` is the answer without the model's thinking, which is in `thinking`; `finish_reason` (`FinishReason`) is 4CE's word, `stop`, `length`, `stopped` (a stream left early) or `other`, never the server's string; `unapplied` names the settings this server could not apply |
| `StreamChunk(text, thinking)` | One piece of a streamed answer: answer text, or thinking |
| `EmbedResult(model, vectors, usage)` | The vectors, in the order of the texts, each of unit length |
| `Usage(prompt_tokens, completion_tokens, reported)` | Token counts: as the server reported them, or estimated (`reported` False) when it reported none |
| `ModelInfo(id, context_tokens, embedding_length, vision, embedding, thinking, thinking_off, loaded)` | A served model, as the server reports it; `None` means it doesn't say. `context_tokens` is the context a request gets now, not the trained length; `thinking_off` is whether the server can switch this model's thinking off |
| `ServerKind` | The model servers 4CE tells apart: `llamacpp` (llama.cpp's server), `ollama`, `vllm`, `lmstudio` (LM Studio and Bionic, which serve one API) and `generic` (any other OpenAI-compatible server) |
| `ModelError` and its kinds | `ModelUnavailable` (503, `model_unavailable`), `ModelTimeout` (504, `model_timeout`), `ModelFailed` (502, `model_failed`), `ModelContextExceeded` (413, `model_context_exceeded`, with `prompt_tokens` and `context_tokens` when known), `ModelUnsupported` (503, `model_unsupported`: an administrator must act). Each has a `reason` (`Reason`) for logs and retries and a fixed message that never quotes the server, the model id, the URL or the key |
| `looks_like_a_path(model)` | Whether a model id is a file path (as llama.cpp's server names a model started without `--alias`); a request refuses such an id, so no path reaches an entry or a log |

A model id is 1 to 200 printable characters with no space at either end. Every check raises `ValueError` with a fixed message. The reprs of requests, messages, images and results leave out text, thinking, images, stop strings and vectors, so one printed into a log carries no content.

## Reading answers

`streams.py` is internal to the package: what the adapters are to read every answer with.

- Lines may end in LF, CRLF or CR, also split between two reads. A line over 1 MiB or a body over 64 MiB is `ModelFailed` (`too_large`).
- Server-sent events: the data lines of one event are joined, an `event: error` is marked, and a comment line (a keep-alive) is reported apart from the events.
- JSON lines, as Ollama's own API streams: one object per line, blank lines skipped. A line that is no JSON object, holds a `NaN`, `Infinity` or `-Infinity` literal, or is nested too deep to read is `ModelFailed` (`unreadable`).
- Thinking written into the answer: a `<think>` block at the very start (whitespace before it allowed) is taken out, also when a tag arrives in pieces, with the blank space after it. A block never closed is all thinking, also when nothing follows the opening tag. A later `<think>` is left alone. An answer in which `</think>` comes first (the server's template opened the block) is thinking up to that tag when the whole answer is held; passed on as it comes, it stays as it is and `late_close` says so.

## Reading refusals

`link.py` is internal to the package: what a server's refusal means, from its status, its text (in any case of letters) and its kind. Status 200 stands for an error inside an answer that had begun. The first line that fits decides:

| The refusal | The error (`reason`) |
| --- | --- |
| 401 or 403 | `ModelUnavailable` (`auth`) |
| 503 saying the model is loading | `ModelUnavailable` (`loading`) |
| "Context size has been exceeded" | from llama.cpp's server `ModelUnavailable` (`pool_full`), from any other `ModelContextExceeded` (`context`) |
| 413, or a known text saying the input doesn't fit | `ModelContextExceeded` (`context`) |
| 429 or 503 | `ModelUnavailable` (`busy`) |
| A text saying images, chat or embeddings are not supported, or 501 to an embedding request | `ModelUnsupported` (`no_vision`, `no_chat`, `no_embeddings`) |
| 404 from any server but llama.cpp's, or a 400 or 404 saying `model '…' not found` or `does not exist` | `ModelUnsupported` (`not_served`) |
| Anything else | `ModelFailed` (`error_event` at status 200, else `failed`) |

A phrase is looked for anywhere in the text, so a server that quotes the request in its refusal can have it classed by the quoted words: a bad request quoting "does not exist" reads as `not_served`. The server's text is matched and never copied into the error. From a context refusal only the token counts are kept, each when the text gives it in at most 10 digits and no more than 2147483647. A `Retry-After` is read as seconds only when it is one digit from 0 to 5.

## Tests

```
uv run pytest core/models
```

No test calls a real model.
