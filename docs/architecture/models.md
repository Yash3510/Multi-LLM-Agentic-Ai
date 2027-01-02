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

How 4CE calls a model. The code is [`core/models`](../../core/models/README.md), whose README has the exact behaviour; this page is for setting a server up and knowing what to expect of it. 4CE talks to one model server, whichever it supports: llama.cpp's server, Ollama, vLLM, LM Studio or Bionic (the development server, on `http://localhost:1234/v1`, which serves LM Studio's API), or any other server with the OpenAI-compatible API. Nothing is tied to a model vendor. The server builds the gateway for health, the `models` command and [the model list](api.md#the-model-list) a signed-in account reads. The worker's [OCR](knowledge.md#ocr) is the one thing in 4CE that calls a model so far.

## Configuration

| Setting | Default | What it does |
| --- | --- | --- |
| `FOURCE_MODEL_SERVER_URL` | unset | The server's OpenAI-compatible base, usually ending in `/v1`. Unset: the gateway is off and every call answers `model_unavailable` (`off`) |
| `FOURCE_MODEL_SERVER_API_KEY` | unset | Sent as a bearer token on every request when set: 1 to 4096 printable ASCII characters, no space at either end |
| `FOURCE_MODEL_SERVER_KIND` | `auto` | `llamacpp`, `ollama`, `vllm`, `lmstudio` (LM Studio and Bionic) or `generic`; `auto` finds the kind on first use |
| `FOURCE_MODEL_TIMEOUT_SECONDS` | 300 | The longest wait on the server, never a limit on a whole answer (1 to 3600) |
| `FOURCE_MODEL_CONCURRENCY` | 4 | Chats and embedding batches in flight per 4CE process (1 to 64); the server sees the sum over every process |

`just models` (`fource-server models`) shows the kind 4CE found (none when an [empty list](#finding-the-servers-kind) leaves it unknown) and each served model with its context and what the server says it can do ([API](api.md#running-it)). `/api/health` reports `"models": "ok"`, `"unavailable"` or `"off"` after one GET of a model list (at most 3 s, never retried, never searching for the kind or waiting for a load), and never answers 503 because of it: a stopped model server leaves the rest of 4CE working. A server still loading its model, or one that refuses the key, shows as `unavailable`.

`GET /api/models` gives a signed-in, approved account the same server's chat models, without its address or key ([API](api.md#the-model-list)). It leaves out the models the server's list marks as embeddings only, which Ollama's, LM Studio's and Bionic's do and llama.cpp's server's, vLLM's and a generic server's don't.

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

## Calls

- `complete(session, request, *, actor, run=None)`: a chat; images on user messages for vision.
- `stream(session, request, *, actor, run=None)`: the same, as it is written. Its text is provisional until the block ends without an error, since usage and the checks arrive with the last event. Leaving the block, or a cancellation, closes the answer, so the server stops writing.
- `embed(session, request, *, actor)`: up to 2048 texts, sent 32 at a time; the vectors come back in the texts' order, checked within the call and of unit length.
- `models()` and `ping()`: what the server serves, and health's question. Neither calls a model or records anything. `models()` reads the list again each time; `models(cached=True)`, which `GET /api/models` uses, gives the one held if it is under a minute old, the same list calls are checked against. A failed read holds nothing, and a server whose [kind isn't kept](#finding-the-servers-kind) is searched and read again each time.

`max_tokens` is required and always sent; every other setting only when set. A model the server doesn't list, or one that can't do what is asked, is refused before anything is sent.

`FOURCE_MODEL_TIMEOUT_SECONDS` covers finding the kind, the list, the wait for a free request and the server accepting it together; a chat's first piece must come within what is left of it, and each later piece within that long of the one before (keep-alive lines are no progress), so a long answer that keeps coming is never cut. An embedding call has one such limit to find the kind and the list, then one for each batch. llama.cpp's `503 Loading model` is waited out with a GET of its list once a second, and the request is then sent once more. A refused or timed-out connection, a 429 or 503, or llama.cpp's full context pool is tried twice more (after 0.5 s and 1 s, or a `Retry-After` of up to 5 s), only before any answer arrived and only within the limit.

## Context and thinking

No prompt is cut silently. 4CE never asks a server to truncate, maps every server's refusal to `model_context_exceeded` with the counts it gives, and where a server may cut a prompt or run past its context without refusing, refuses an answer whose reported counts show it: fewer prompt tokens than one per 8 bytes of text (LM Studio, Bionic and generic servers), or more tokens in all than the model's known context (those, llama.cpp's server and Ollama). Callers then split or shorten the input, or pick a model with a longer context (`ModelInfo.context_tokens`).

The model's thinking is kept apart from the answer (`ChatResult.thinking`, `StreamChunk.thinking`), read from each server's own field or a leading `<think>` block. `allow_thinking=False` sends each server's switch; when thinking arrives anyway, or can't be switched off, `unapplied` names `thinking`. A block the model's template opened shows only its closing tag: a whole answer is split at that tag, a stream keeps it in the text and `unapplied` names `thinking`.

## Evidence and privacy

- **Callers:** the worker's [OCR](knowledge.md#ocr) is the first: `complete`, one page's picture a call, in a transaction per page.
- **`model.call`:** every call that returns is added to the caller's session, so it is committed with the caller's work or not at all: the SHA-256 of the request as built (the model, the messages with each image as its own SHA-256, the settings that were set; or the texts) and of the answer's text without the thinking, or of the vectors, with what the [ledger page](ledger.md#entries) lists. One request and answer hash alike on every server. A stream left early is recorded as `stopped`. A failed call records nothing, and so does a stream that failed, even when the caller caught the error. A call made for a run takes its id as `run`, and the entry's `run` field holds it ([ADR-0051](../adr/0051-chats-and-runs-first-as-direct-answers.md)); without `run` the field is null, and the refs and hashes are the same either way. No caller passes it yet.
- **The canonical form** is the ledger's own (`fource.ledger.canonical`): JSON with sorted keys, no spaces and UTF-8 text, with numbers as Python writes them (`0.0`, `1e-07`). For floats that is not RFC 8785, so recompute these hashes with `chat_inputs`, `embed_inputs` and `vectors_sha256`, or with Python's `json.dumps(…, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`.
- **Logs** (`fource.models`) carry one line per call (the operation, the model, the server's kind, the outcome and the milliseconds) and one per retry; never the prompt, the answer, the URL, the key or a server's error text, which can quote the request. Error messages never name a model id. The `httpx` and `httpcore` loggers stay at WARNING whatever the root level, because below it they write the URL, host and port; never lower them.
- **Egress:** the client reads no proxy, certificate or credential setting from the environment, follows no redirect, asks for uncompressed answers, caps an answer at 64 MiB and a stream line at 1 MiB, and talks only to the configured server. Images go as data, never as a URL a server would fetch. Nothing is sent for a model Ollama would run on another host. An import contract keeps the HTTP library out of every other package.

## Errors

| Code | Status | When (`reason`) |
| --- | --- | --- |
| `model_unavailable` | 503 | Off, unreachable, the key refused, or still loading or busy after the waits (`off`, `unreachable`, `auth`, `loading`, `busy`, `pool_full`, `unavailable`) |
| `model_timeout` | 504 | Nothing within `FOURCE_MODEL_TIMEOUT_SECONDS` (`timeout`) |
| `model_failed` | 502 | Any other answer: an error, an unreadable, unfinished or over-large answer, a broken connection (`failed`, `unreadable`, `broken`, `error_event`, `ended`, `too_large`); never retried |
| `model_context_exceeded` | 413 | The input doesn't fit, or the server cut it or ran past its context (`context`, `cut`, `shifted`): split or shorten it, or use a longer context |
| `model_unsupported` | 503 | For an administrator: the model isn't served, is named by a file path, would be served from another host, or can't do what was asked (`not_served`, `unnamed`, `remote`, `no_vision`, `image_type`, `no_embeddings`, `no_chat`), or no chat model is set (`no_chat_model`, which nothing raises yet: it is for [ADR-0051](../adr/0051-chats-and-runs-first-as-direct-answers.md)'s chat routes) |

Each message is fixed for its reason and never quotes the server. No endpoint calls a model yet, so none of these reaches an API client; `fource-server models` prints the message, and `GET /api/models` answers `reachable: false`.

## How it grows

The registry and hardware profiles (WP-MD-02) map roles and capabilities to a server and a model id and give the gateway one server per configured name; the router (WP-MD-03) picks one per request, falls back on `model_unavailable` and `model_unsupported`, and adds the exact context guard before sending (ADR-0005); structured outputs (WP-PS-03) come as profile rows. None of them changes the requests or the entry.

## Known limits

- A call the server received but that failed has no entry.
- LM Studio, Bionic and generic servers give no sign of a cut embedding input.
- Text denser than 8 bytes a token could be refused as cut on LM Studio, Bionic and generic servers.
- An Ollama reached as `generic` is called through its OpenAI-compatible routes, where only the checks after an answer guard the context and remote models can't be seen.
- The concurrency cap is per process; one server.

## Live tests

[`core/models/tests/test_live.py`](../../core/models/tests/test_live.py) runs the gateway against a real model server, by hand only, never in `just check` or CI. It shows what a stand-in can't: the kind found, the context a request really gets, thinking off and on, a stream, an over-long prompt refused, `top_k` applied or named as unapplied, vectors of unit length and an over-long text refused, an image read and a text model refusing one, and Ollama keeping a model another client loaded.

| Variable | What it names |
| --- | --- |
| `FOURCE_TEST_MODEL_URL` | The server's OpenAI-compatible base |
| `FOURCE_TEST_MODEL_KEY` | The server's key, when it wants one |
| `FOURCE_TEST_MODEL_CHAT` | A chat model that reads text only |
| `FOURCE_TEST_MODEL_EMBED` | An embedding model |
| `FOURCE_TEST_MODEL_VISION` | A chat model that reads images |

Set them in the shell. Never write a model's id, file name or tag into a tracked file. These tests give the server 900 s for each wait, for a slow machine's model loads, and a selected test that lacks its server or model fails, never skips.

| Run | Tests |
| --- | --- |
| `just test-modelserver -k chat` | Six with the chat model: the kind and the list, thinking, a stream, an over-long prompt, `top_k` and an image refused |
| `just test-modelserver -k embed` | One, with the embedding model. On llama.cpp's server, Ollama and vLLM it also sends a text of about 11,000 tokens, which the model's limit must be below |
| `just test-modelserver -k vision` | One |
| `just test-modelserver -k ollama` | One, for Ollama only, with the chat model: a call does not reload a model another client loaded. It unloads that model once |
| `just test-modelserver` | All nine, for an Ollama that has the three models |

Keep a server started for these on 127.0.0.1, and run one at a time.

**llama.cpp's server, natively,** serves one model when it is started with one model file (`-m`), as here, so it is started three times, each time with `--alias`:

```
llama-server --host 127.0.0.1 --port 58080 -m <chat model file> --alias chat-model -c 4096
llama-server --host 127.0.0.1 --port 58080 -m <embedding model file> --alias embed-model --embeddings -ub 2048 -b 2048
llama-server --host 127.0.0.1 --port 58080 -m <vision model file> --mmproj <its projector file> --alias vision-model
```

With `FOURCE_TEST_MODEL_URL` set to `http://127.0.0.1:58080/v1` and the three ids to `chat-model`, `embed-model` and `vision-model`, run `-k chat` against the first, `-k embed` against the second and `-k vision` against the third.

**Ollama, natively,** serves all three in one run. Give it a model store of its own, apart from the one in everyday use: set `OLLAMA_HOST=127.0.0.1:51434`, `OLLAMA_MODELS` to a folder of its own and `OLLAMA_NO_CLOUD=1` for `ollama serve`, then pull the three models with the same `OLLAMA_HOST`. Set `FOURCE_TEST_MODEL_URL` to `http://127.0.0.1:51434/v1` and the three ids to their tags, and run `just test-modelserver`.

**In containers,** the same servers listen on the same ports of the host's loopback only:

```
docker run --rm -p 127.0.0.1:58080:8080 -v <model folder>:/models:ro ghcr.io/ggml-org/llama.cpp:server --host 0.0.0.0 --port 8080 -m /models/<chat model file> --alias chat-model -c 4096
docker run --rm --name fource-test-ollama -p 127.0.0.1:51434:11434 -e OLLAMA_NO_CLOUD=1 -v <model store>:/root/.ollama ollama/ollama
```

The other two llama.cpp roles take the arguments shown above, and `docker exec fource-test-ollama ollama pull <tag>` fetches a model into Ollama's store.

**A server already running,** such as Bionic or LM Studio with a text model loaded: set the URL and the chat model's id, and run `just test-modelserver -k chat`.

## Unverified

No test that `just check` or CI runs calls a real model server: a fake plays each kind, and the [live tests](#live-tests) are run by hand. llama.cpp's server and Ollama have been run by hand only against the gateway as it was before it was brought into the repository, and it has been fixed since. vLLM, LM Studio and Bionic have not been run, so what this page says of them comes from their documentation; Bionic's port and whether it serves LM Studio's own model list are unverified until a run by hand, which records here the kind `just models` found and what its embedding answers report as usage.

## Decisions

[ADR-0045](../adr/0045-model-gateway.md).

## Acceptance

`core/models/tests/`: a stand-in transport plays each kind of server, and a small HTTP server on 127.0.0.1 shows what a stand-in can't; `test_live.py` there is the [check against real servers](#live-tests), by hand. `apps/server/tests/test_api.py`, `test_cli.py` and `test_models.py` cover health, the `models` command and `GET /api/models` with the same stand-in.
