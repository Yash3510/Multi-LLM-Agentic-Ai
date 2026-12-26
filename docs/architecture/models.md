---
title: Model gateway
type: architecture
status: active
owner: R1
updated: 2026-12-26
covers:
  - core/models/
tags: [4ce, architecture, models, security]
---

# Model gateway

How 4CE calls a model. The code is [`core/models`](../../core/models/README.md), whose README has the exact behaviour; this page is for setting a server up and knowing what to expect of it. 4CE talks to one model server, whichever it supports: llama.cpp's server, Ollama, vLLM, LM Studio or Bionic (the development server, on `http://localhost:1234/v1`, which serves LM Studio's API), or any other server with the OpenAI-compatible API. Nothing is tied to a model vendor. The server builds the gateway for health and the `models` command; nothing in 4CE calls a model yet.

## Configuration

| Setting | Default | What it does |
| --- | --- | --- |
| `FOURCE_MODEL_SERVER_URL` | unset | The server's OpenAI-compatible base, usually ending in `/v1`. Unset: the gateway is off and every call answers `model_unavailable` (`off`) |
| `FOURCE_MODEL_SERVER_API_KEY` | unset | Sent as a bearer token on every request when set: 1 to 4096 printable ASCII characters, no space at either end |
| `FOURCE_MODEL_SERVER_KIND` | `auto` | `llamacpp`, `ollama`, `vllm`, `lmstudio` (LM Studio and Bionic) or `generic`; `auto` finds the kind on first use |
| `FOURCE_MODEL_TIMEOUT_SECONDS` | 300 | The longest wait on the server, never a limit on a whole answer (1 to 3600) |
| `FOURCE_MODEL_CONCURRENCY` | 4 | Chats and embedding batches in flight per 4CE process (1 to 64); the server sees the sum over every process |

`just models` (`fource-server models`) shows the kind 4CE found and each served model with its context and what the server says it can do ([API](api.md#running-it)). `/api/health` reports `"models": "ok"`, `"unavailable"` or `"off"` after one GET of a model list (at most 3 s, never retried, never searching for the kind or waiting for a load), and never answers 503 because of it: a stopped model server leaves the rest of 4CE working. A server still loading its model, or one that refuses the key, shows as `unavailable`.

## Finding the server's kind

With `auto`, the first use that needs it (listing the models or calling one, never health) asks with GET requests only, each with the key, to the configured server only, following no redirect: the shape of the `/models` list (where llama.cpp's server and vLLM name themselves), then Ollama's own routes, then LM Studio's own list; any other server is `generic`. Each kind but `generic` rests on two signals that agree, and an empty list proves nothing. A kind found is kept while the process runs (a `generic` whose list was empty is looked for again); a refused key, no server or a server error keeps nothing, and the next use asks again. After replacing the server behind the same URL, restart 4CE or set `FOURCE_MODEL_SERVER_KIND`.

## Starting each server for 4CE

- **llama.cpp's server:** start it with `--alias`, or a model's id is its file's path, which 4CE refuses; keep its templates on (`--no-jinja` leaks thinking into the answer and ignores the switch that turns it off); leave `--context-shift` off; start it with `-np N --kv-unified-per-slot <context>` (or `--no-kv-unified` with `-c` of N times the context) and keep `FOURCE_MODEL_CONCURRENCY` at most N, because by default its four slots share one context pool that several long requests can exhaust (with a shared pool, keep the concurrency at 1 for long inputs); start an embedding model with `--embeddings` and with `-ub` and `-b` at or above the longest chunk; in router mode, give embedding models a preset with embeddings on.
- **Ollama:** start it with `OLLAMA_NO_CLOUD=1`, so no cloud or remote model can send a request to another host (4CE refuses those it can see); set the context with `OLLAMA_CONTEXT_LENGTH` or a Modelfile's `num_ctx` (4096 by default on a CPU; an embedding model's Modelfile may set less); raise a long-context embedding model's `num_batch` in its Modelfile, since its runner refuses an input over the batch; set the idle unload with `OLLAMA_KEEP_ALIVE` (5 minutes by default); and let 4CE reach it by a local name or address, since an Ollama bound to the loopback answers 403 to any other Host name. 4CE sends no context size, keep-alive or context-shift setting: a value other than the loaded model's would reload it.
- **vLLM:** set `--max-model-len` and `--served-model-name`, a `--reasoning-parser` for models that think, and `--runner pooling` for embedding models.
- **LM Studio and Bionic:** load each model with the context length wanted, and turn on separate reasoning output. Their embedding limits are undocumented and their counts zero, so keep each chunk below the model's context. `config.parallel` in `/api/v1/models` is a loaded model's number of parallel slots.
- **Any server:** run it with reasoning separated, so thinking never lands in an answer; set `FOURCE_MODEL_CONCURRENCY` at most to its parallel slots, counting every 4CE process; and set `FOURCE_MODEL_TIMEOUT_SECONDS` above its slowest model load plus prefill.

## What differs per server

| | `llamacpp` | `ollama` | `vllm` | `lmstudio` | `generic` |
| --- | --- | --- | --- | --- | --- |
| API | OpenAI-compatible | Ollama's own (`/api/chat`, `/api/embed`) | OpenAI-compatible | OpenAI-compatible | OpenAI-compatible |
| `top_k`, `min_p` | sent | sent | sent | `top_k` only | not sent |
| Repetition penalty | `repeat_penalty` | `repeat_penalty` | `repetition_penalty` | `repeat_penalty` | not sent |
| Thinking off | `enable_thinking: false` and `reasoning_effort: none` | `think: false` | as llama.cpp | `reasoning_effort: none` | nothing |
| Context read from | `/v1/models` (`meta.n_ctx`) | `/api/ps`, once loaded | `max_model_len` | the loaded instance in `/api/v1/models` | `max_model_len`, if listed |
| Image types | PNG, JPEG, WebP, GIF | PNG, JPEG, WebP | PNG, JPEG | PNG, JPEG | PNG, JPEG |
| An over-long input | refused | refused | refused | may be cut or answered empty: checked after the answer | checked after the answer |

A setting not sent is named in the answer's `unapplied`, never assumed. So is the thinking switch where the server says a model's thinking can't be off; a model known not to think is sent no switch.

## Decisions

[ADR-0045](../adr/0045-model-gateway.md).
