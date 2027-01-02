# fource-models

The model gateway: what is to be the one way 4CE calls a model (master plan §7.6), through the configured model server: llama.cpp's server, Ollama, vLLM, LM Studio, Bionic, or any other OpenAI-compatible server. So far it holds the types (what a caller asks a model, what a call is to give back and the errors it can end with), the [gateway](#the-gateway), which finds a server's kind, lists its models, says whether it is up and sends [a chat](#a-chat) for its whole answer or [as it is written](#streamed-answers) and [texts to be embedded](#embeddings), refusing what it can't serve, [within limits](#time-limits-and-the-cap) on time and on requests in flight, and recording each call that ends well as a `model.call` entry, and, not public, the one HTTP client for the server, the readers of its answers and refusals, what differs between the server kinds, the search that finds a kind and, for the OpenAI-compatible API and Ollama's own, chat requests and answers, model lists and embeddings. The [server](../../apps/server/README.md) builds a gateway for its health check and its `models` command; so far the one caller of a model is the worker's OCR ([`core/knowledge`](../knowledge/README.md)).

**Owner:** R1 · **Decisions:** [ADR-0045](../../docs/adr/0045-model-gateway.md) · **Page:** [model gateway](../../docs/architecture/models.md)

## Public API

| Name | What it is |
| --- | --- |
| `Gateway(link, *, kind, timeout, concurrency)`, `open_gateway(settings, *, transport=None)` | The [gateway](#the-gateway) to one model server: `complete()`, `stream()`, `embed()`, `models()`, `ping()`, `kind`, `configured` and `close()`. `open_gateway` builds it from the settings; `transport` is for tests |
| `ChatStream` | What [`stream()`](#streamed-answers) gives: iterate it for `StreamChunk`s. After its block it has `finish_reason`, `usage` and `unapplied`, and `failed` with its `error` |
| `chat_inputs(request)` | The SHA-256 a [`model.call` entry](#a-chat) holds for a chat request, so whoever holds the request can recompute it |
| `embed_inputs(request)`, `vectors_sha256(vectors)` | The two SHA-256s a [`model.call` entry](#embeddings) holds for an embedding call: of the request, and of the vectors it gave back |
| `ModelServer` | The protocol both wire adapters meet (`kind`, `listed_as`, `catalogue`, `chat`, `embed`): the OpenAI-compatible API with a profile per server kind, or Ollama's own API |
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

The reason `no_chat_model` is not one the gateway raises: it is for a caller with no chat model set, and nothing raises it yet.

A model id is 1 to 200 printable characters with no space at either end. Every check raises `ValueError` with a fixed message. The reprs of requests, messages, images and results leave out text, thinking, images, stop strings and vectors, so one printed into a log carries no content.

## The gateway

`gateway.py` holds one server: the one `FOURCE_MODEL_SERVER_URL` names, with the key, kind, time limit and concurrency cap of the other [settings](../common/README.md). Without a URL it is off: `configured` is false, `models()`, `complete()`, `stream()` and `embed()` raise `ModelUnavailable` (`off`) and `ping()` is false. Building it sends nothing.

- The kind is the one `FOURCE_MODEL_SERVER_KIND` sets, or with `auto` what [the search](#server-kinds) finds on the first `models()`, `complete()`, `stream()` or `embed()`, one search at a time. A kind the search says to keep is kept for the life of the gateway; a search that fails or says not to keep leaves `kind` unknown, and the next call searches again.
- `models()` gives the server's models, one `ModelInfo` each, asked for afresh and within the time limit (`ModelTimeout` past it). It raises whatever ends the search or the list. It calls no model and records nothing. The last list is kept, and a chat or an embedding call uses it while it is no more than a minute old. So does `models(cached=True)`, for a caller that asks often: while the list is that new it is given without asking the server, so it may be of a server that has since stopped. A list that could not be read is not kept: with none that new, a server that is down or refuses the key is asked on every call. And a server whose kind the [search](#server-kinds) says not to keep is searched and its list read again on every call.
- `ping()` is one GET of one model list with the key: `<root>/api/tags` once the kind is `ollama`, else `<base>/models`, also while the kind is unknown. It never searches, waits for a load or tries again. It is true for a 200 whose body is a JSON object, and false for anything else, for no answer within 3 s and without a server.
- Chats and embedding batches are held to the [cap](#time-limits-and-the-cap) on requests in flight; `models()` and `ping()` are not.

## A chat

`complete(session, request, actor=, run=None)` sends a `ChatRequest` and gives back the whole answer as a `ChatResult`. It reads it as a stream, as both adapters always ask for it, so a whole answer ends well by the same rule as a [streamed](#streamed-answers) one. What is refused, checked, recorded and logged below holds for both.

- What the server's list rules out is refused as `ModelUnsupported` before anything is sent. An id is compared as the server lists it (Ollama serves `<id>` as `<id>:latest`); one that a list up to a minute old doesn't hold is looked for once more in a fresh one, and then is `not_served`. A model Ollama would run on another host is `remote`, a chat to an embedding model `no_chat`, images to a model without vision `no_vision`, and an image of a type the server's kind doesn't take (the [table below](#server-kinds)) `image_type`.
- LM Studio and generic servers may answer any internal error with 404, so when one of them refuses a chat as not served, the list is fetched again: the call is `not_served` only if the id has gone from it, else `ModelFailed` (`failed`).
- The result holds the requested id, the answer's text, apart from it the thinking, the finish reason and the settings the server could not apply. The thinking is what the server sent in its own field and what it wrote into the text as [a `<think>` block](#reading-answers), one its template opened included; thinking that arrives although `allow_thinking=False` adds `thinking` to the settings not applied. The token counts are the server's when it gives a prompt count above zero and an answer count; otherwise both are estimated at one token per 4 bytes, of the messages' text and of the text and thinking that arrived (images are not counted).
- Some servers can cut an over-long prompt, or shift their context while answering, without refusing ([the kinds](#server-kinds) with a floor or shift check). For them, when the prompt count is above zero and the answer count is given: fewer prompt tokens than one per 8 bytes of the messages' text is `ModelContextExceeded` (`cut`), and prompt and answer tokens together above the model's known context `ModelContextExceeded` (`shifted`). The answer is dropped.
- Once a whole answer has arrived, a `model.call` entry is added to the caller's session, so it is committed with the caller's work or not at all ([what it holds](../../docs/architecture/ledger.md#entries)). Its `inputs_sha256` is `chat_inputs(request)`: the SHA-256 of the request as the caller built it, in the ledger's canonical JSON, with each image as its own SHA-256 and only the settings that were set. It is never made from what one server is sent, so a request hashes alike on every server.
- A call made for a run takes its id as `run`, and the entry's `run` field holds it ([ADR-0051](../../docs/adr/0051-chats-and-runs-first-as-direct-answers.md)); without `run` the field is null. The refs and hashes are the same either way.
- A call that fails raises a `ModelError` and records nothing, [within the time limit](#time-limits-and-the-cap) or past it.
- Each `complete()` or `embed()` that returns or fails with a `ModelError` writes one INFO line to `fource.models`: the operation (`chat`, `chat.stream` for a stream, or `embed`), the model id, the server's kind (`unknown` before it is found), `ok` or the error's code and reason, and the milliseconds. Never a prompt, an answer, the URL, the key or the server's text. A stream's line follows how the call ends: a chat refused before the block is written with that error; a block that ends without an error writes `ok`, or the error of a stream that failed; a `ModelError` that leaves the block is written as the call's, even one that other code in the block raised; and a block that raises anything else, a cancellation included, writes no line, even if the stream had failed.

## Streamed answers

`stream(session, request, actor=, run=None)` is an async context manager that gives a `ChatStream`. Iterating it gives `StreamChunk`s, answer text or thinking, as the server writes them.

- The text is provisional until the block ends without an error: the token counts, and so the [two checks on them](#a-chat), come with the answer's last event. A reply can fail after all of its text has arrived.
- Leaving the block early, or a cancellation, closes the request, so the server stops writing.
- After a block that ends without an error, the stream has `finish_reason`, `usage` and `unapplied`, and the call is recorded as `complete()` records it, with `operation` `chat.stream`. A block left before the answer ended is recorded too: `finish_reason` `stopped`, the hash of the text given so far and estimated counts, with no check on them.
- A stream that failed records nothing, even when the caller caught the error: `failed` is then true and `error` holds the `ModelError`. A block that raises records nothing either, and a cancellation that leaves the block is one such. To stop a stream and still have it recorded, cancel the reading inside the block, which then ends as one left early.
- A `<think>` block is taken out as it comes. One the model's template opened shows only its closing tag, and taking it out would hold every answer back, so it stays in the text and `unapplied` names `thinking`.

## Embeddings

`embed(session, request, actor=)` sends an `EmbedRequest` and gives back an `EmbedResult`: one vector for each text, in the order of the texts, each scaled to unit length.

- The texts go in batches of 32, one request each, one after another.
- Refused before anything is sent: a model the list says gives no embeddings (`no_embeddings`: an Ollama model without the `embedding` capability, an LM Studio model of another `type`), and, [as for a chat](#a-chat), an id the list doesn't hold or one Ollama would run on another host. The other kinds' lists don't say what a model is for. A 404 from LM Studio or a generic server is read as for a chat too.
- The vectors of one call must all have one length, which is the list's embedding length where the server gives one, and none may be all zero or have a length a float can't hold in full precision (infinite, or below about 2.2e-308); otherwise the call is `ModelFailed` (`unreadable`). Nothing is kept from one call to the next, so a model swapped behind the same id is never held to the old length.
- A text the server refuses as too long fails its whole batch, so the call. LM Studio and generic servers document no such refusal, and no check is made after an embedding, so there a caller keeps each text below the model's context.
- The token count is the sum of the batches' counts when every batch gave one above zero; otherwise it is estimated for all the texts at one token per 4 bytes (`reported` False). There are no answer tokens.
- Once every batch has arrived, a `model.call` entry is added to the caller's session, as for a chat ([what it holds](../../docs/architecture/ledger.md#entries)). Its `inputs_sha256` is `embed_inputs(request)`, of `{"model", "texts"}`, and its `outputs_sha256` is `vectors_sha256` of the scaled vectors, of `{"vectors"}`: both in the ledger's canonical JSON, with each number as Python writes it (`0.0`, `1e-07`), which for such numbers differs from RFC 8785. A failure in any batch ends the call: nothing is recorded and no vector is given.

## Time limits and the cap

`FOURCE_MODEL_TIMEOUT_SECONDS` limits each wait on the server, never the whole answer, so a long answer that keeps coming is not cut. Past it the call is `ModelTimeout`, the answer is closed and nothing is recorded.

- Finding the kind, the list, waiting for a free request and for the server to accept the request come within one limit. The first piece of the answer must come within what is left of it, and each later piece within the limit of the one before.
- Only text or thinking is progress: a keep-alive line never extends the limit.
- Only the time spent waiting for the server counts, not the time a caller takes over a piece.
- An [embedding call](#embeddings) has one limit to find the kind and the list, and then one for each batch, the wait for a free request included; the call as a whole has none.

Each gateway holds at most `FOURCE_MODEL_CONCURRENCY` chats and embedding batches in flight. A chat takes its place before it is sent and gives it back once its answer is closed, so a stream holds it until its block ends; a batch holds one for its one request. Waiting for a place counts against the limit.

## The client

`link.py` is internal to the package and the only module that sends a request to a model server: every list, probe and call goes through it. It reads no proxy, certificate or credential setting from the environment, follows no redirect, asks for answers uncompressed and sends the key, when one is set, as `Authorization: Bearer`. It has 5 s to connect and no read limit of its own on a request. Importing it keeps the `httpx` and `httpcore` loggers at WARNING, below which they write the server's URL, host and port. An error it raises for a failed connection or an unreadable body carries no HTTP library error as its cause, since that can quote the key or the server's bytes.

A list or a probe is one GET with 2 s to connect. Made for a call, which has a deadline, each wait for the server's data lasts at most what was left of the call's time when the GET was sent; without a deadline, as `ping()` asks, at most 5 s. 401 or 403 is `ModelUnavailable` (`auth`), no connection or a time-out `unreachable`, any other 5xx `unavailable`; llama.cpp saying its model is loading is asked again once a second until the deadline, and without one is `loading` at once. Any other answer is given back with its status. A body over 64 MiB is `ModelFailed` (`too_large`), one that can't be decoded `unreadable`, a broken connection `broken`.

A request is a POST of JSON, and its answer is given as it arrives once its status is 200. Only what is safe to send again is sent again, and only before any answer:

- A refused or timed-out connection, a busy server (429, 503) and llama.cpp's full context pool are tried twice more, after 0.5 s and 1 s, or after the `Retry-After` the answer gives. A pause that would pass the deadline is not taken: the last error is raised instead.
- While llama.cpp says its model is loading, its list is asked for once a second, then the request is sent once more. Still loading at the deadline is `ModelUnavailable` (`loading`), and a list request that fails ends the call with its own error.
- Any other refusal is classed as below, from the first 64 KiB of its text, and not sent again. A connection that breaks after the request left is `ModelFailed` (`broken`), also while the answer arrives; an answer that can't be decoded is `unreadable`.

Leaving the answer early closes it, so the server stops writing. Each of those two further tries writes one INFO line to `fource.models` with the reason and the attempt's number.

## Reading answers

`streams.py` is internal to the package: what the adapters read every answer with. There are two adapters: the [OpenAI-compatible](#openai-compatible-chats) one reads server-sent events and whole answers, [Ollama's](#ollamas-own-api) JSON lines and whole answers. The gateway reads each chat's text through the `<think>` splitter, holding the whole answer for `complete()` and passing it on as it comes for `stream()`.

- Lines may end in LF, CRLF or CR, also split between two reads. A line over 1 MiB or a body over 64 MiB is `ModelFailed` (`too_large`).
- A whole answer, one that is not streamed, is held to the same 64 MiB.
- An embedding is kept only as a list of finite numbers. Anything else in it, `true`, text, `NaN` or a number too large for a float included, is `ModelFailed` (`unreadable`).
- Server-sent events: the data lines of one event are joined, an `event: error` is marked, and a comment line (a keep-alive) is reported apart from the events.
- JSON that holds half of a surrogate pair on its own (`\ud83d`), which no UTF-8 text can hold, is `ModelFailed` (`unreadable`), in an answer and in a list alike.
- JSON lines, as Ollama's own API streams: one object per line, blank lines skipped. A line that is no JSON object, holds a `NaN`, `Infinity` or `-Infinity` literal, or is nested too deep to read is `ModelFailed` (`unreadable`).
- Thinking written into the answer: a `<think>` block at the very start (whitespace before it allowed) is taken out, also when a tag arrives in pieces, with the blank space after it. A block never closed is all thinking, also when nothing follows the opening tag. A later `<think>` is left alone. An answer in which `</think>` comes first (the server's template opened the block) is thinking up to that tag when the whole answer is held; passed on as it comes, it stays as it is and `late_close` says so.
- A finish reason is kept as `stop` or `length`, anything else as `other`, and a token count only when it is a whole number from 0 to 2147483647: a server's own words and odd numbers go no further.

## Reading refusals

`link.py` also says what a server's refusal means, from its status, its text (in any case of letters) and its kind. Status 200 stands for an error inside an answer that had begun. The first line that fits decides:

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

## Server kinds

`profiles.py` is internal to the package. `PROFILES` holds what differs between the servers, one row of data for each `ServerKind`. Both adapters' requests are built from it, and the gateway's checks follow it.

| Kind | Top-k, min-p and the repetition penalty go as | Thinking is switched off with | Image types | Checks after an answer |
| --- | --- | --- | --- | --- |
| `llamacpp` | `top_k`, `min_p`, `repeat_penalty` | `chat_template_kwargs.enable_thinking: false` and `reasoning_effort: "none"` | PNG, JPEG, WebP, GIF | shift |
| `ollama` | `top_k`, `min_p`, `repeat_penalty` | `think: false` | PNG, JPEG, WebP | shift |
| `vllm` | `top_k`, `min_p`, `repetition_penalty` | the same two as `llamacpp` | PNG, JPEG | none |
| `lmstudio` | `top_k`, no name for min-p, `repeat_penalty` | `reasoning_effort: "none"` | PNG, JPEG | floor, shift |
| `generic` | no names | nothing | PNG, JPEG | floor, shift |

A setting with no name is not sent, and the reply names it as not applied. The floor and shift checks are for the kinds whose server can cut a prompt, or shift its context, without refusing; the gateway makes them [after an answer](#a-chat), and refuses an image of a type the kind doesn't take.

`detect` finds the kind with GET requests only, in this order, where `<base>` is the server's URL and `<root>` the same without a trailing `/v1`:

1. `<base>/models`: a list of at least one model, every one owned by `llamacpp`, with a top-level `models` array or a `status` on every model, is `llamacpp`. Every one owned by `vllm` with `max_model_len`, and a `version` from `<root>/version`, is `vllm`.
2. A `version` from `<root>/api/version` and exactly `Ollama is running` from `<root>/` is `ollama`.
3. `<root>/api/v1/models` listing models that all carry `key` and `loaded_instances` is `lmstudio`.
4. Anything else is `generic`.

With the kind it says whether to keep it: always, except a `generic` whose `<base>/models` listed no model. An error the client raises for one of these GETs ends the search: a refused key, no server or a server error as `ModelUnavailable`; a body over 64 MiB, one that can't be decoded or a broken connection as `ModelFailed`. Any other answer without a kind's signals, JSON or not, is no signal, and the search goes on. llama.cpp loading its model is waited out until the deadline.

## OpenAI-compatible chats

`openai_api.py` is internal to the package: the chat, model list and embedding routes of llama.cpp's server, vLLM, LM Studio, Bionic and any other OpenAI-compatible server. Ollama has [its own adapter](#ollamas-own-api).

A chat is a POST to `<base>/chat/completions` with:

- `model`, `max_tokens` (never `max_completion_tokens`, which some servers ignore) and `messages`. A message with images goes as content parts, its text first and each image as a data URL, so no server is asked to fetch anything.
- `temperature`, `top_p`, `seed` and `stop`, each only when set; top-k, min-p and the repetition penalty under the names in the table above.
- With `allow_thinking=False`, the kind's switch, unless the model is known not to think. Where the kind has no switch, or the server says this model's thinking can't be off, nothing is sent and the reply names `thinking` as not applied.
- `stream: true` with `stream_options.include_usage`, so every answer is read the same way.

The answer is read as server-sent events up to `data: [DONE]`. Each event before it must hold one JSON object, else the answer is `ModelFailed` (`unreadable`):

- The first choice's content and its thinking (`reasoning_content`, or else `reasoning`) are passed on as pieces as they arrive. Comment lines and anything after `[DONE]` carry nothing. The adapter passes on a `<think>` block written into the content as it is; the gateway takes it out.
- An answer ends well only with a finish reason and `[DONE]`; otherwise it is `ModelFailed` (`ended`). Its ending gives the finish reason and the prompt and completion token counts, as [above](#reading-answers).
- An `event: error`, or an event with a top-level `error`, fails the answer with what its text means as a refusal at status 200, also when `[DONE]` follows.
- Leaving a chat early closes the request.

The adapter itself refuses nothing before sending; the [gateway](#a-chat) does.

## OpenAI-compatible model lists

A server's models are read with GET requests only, into one `ModelInfo` each (`Catalogue`, in `profiles.py`, holds them). What a server doesn't say stays `None`, except two facts of an LM Studio model, given under the table.

The list is `<base>/models`. A refused key, no server or a server error is [the client's](#the-client) own error; any other status but 200 is `ModelFailed` (`failed`), and a body that is no JSON object, or a `data` that is neither a list nor `null`, is `ModelFailed` (`unreadable`). An entry without a text `id` is left out. One id that [looks like a file path](#public-api) refuses the whole list with `ModelUnsupported` (`unnamed`).

| Kind | Context a request gets | Vision, embedding and thinking | `loaded` |
| --- | --- | --- | --- |
| `llamacpp`, one instance | `meta.n_ctx` | vision only, from `<root>/props` (`modalities.vision`) | `True` |
| `llamacpp`, its router (an entry has a `status`) | `meta.n_ctx`, which it gives for a loaded model | not said; `/props` is not asked, since it speaks for no one model | `status.value` is `loaded` |
| `vllm` | `max_model_len` | not said | `True` |
| `lmstudio` | the loaded instance's `config.context_length` | from `<root>/api/v1/models`, below | `True` when a loaded instance has the id, `False` when only a model's key does |
| `generic` | `max_model_len`, when listed | not said | not said |

llama.cpp's `meta.n_embd` is also read, as the embedding length. A model's trained length (the router's `context_length`, LM Studio's `max_context_length`) is never used.

LM Studio's ids are looked up in its own list, among the loaded instances' ids first and then the models' keys: `capabilities.vision`, an embedding model by `type`, thinking when `capabilities.reasoning` is there, and whether its `allowed_options` hold `off`. Two of these read a missing answer as no: a matched model is an embedding model only when its `type` is `embedding`, so one with no `type` counts as not one, and `capabilities` without `reasoning` means no thinking. An id in neither is listed with nothing known about it. `/api/v1/models` and `/props` fail like the first list, except that a status the client gives back other than 200, a 404 for one, is no error: what they would have said stays unknown.

## OpenAI-compatible embeddings

An embedding is a POST to `<base>/embeddings` with `model` and `input` only: no `dimensions`, which servers treat differently, and no `encoding_format`. [The client](#the-client) sends it, retries it and classes its refusals like any other request.

The answer's vectors are matched to the texts by their `index`, whatever order the server used, and each index from 0 to one less than the number of texts must appear once: a missing, repeated or unknown one is `ModelFailed` (`unreadable`), and so is a vector that is not one ([above](#reading-answers)). The prompt tokens the server reported go back with the vectors, zero included; a count that is no whole number in range is none. The vectors are as the server sent them: not scaled, and their lengths are not compared. [The gateway](#embeddings) does both.

## Ollama's own API

`ollama_api.py` is internal to the package: the chat, embedding and model list routes of Ollama itself, at `<root>`. Its OpenAI-compatible routes are not used for these, since they cut an over-long prompt or embedding input without saying so.

A model list is read from `<root>/api/tags` and `<root>/api/ps` into the same `Catalogue`:

- Vision, embedding and thinking come from a model's `capabilities`; one that lists none reads as none of the three. The embedding length is `details.embedding_length`.
- The context a request gets is `context_length` in `/api/ps`, which names loaded models only: it is unknown until the model is loaded, and the trained length is never used. `loaded` is whether `/api/ps` names it. Whether thinking can be switched off is not said.
- A model Ollama would run on another host is not among the models: one with a `remote_host` or `remote_model`, or with the tag `cloud` or a tag ending in `-cloud`, in any case of letters. Its id is kept apart (`Catalogue.remote`), and [a chat](#a-chat) that names it is refused (`remote`).
- A row without a text `name` is left out, and no name refuses the list. A refused key, no server or a server error is [the client's](#the-client) own error; any other status than 200 is `ModelFailed` (`failed`), and a body that is no JSON object, or `models` that is neither a list nor `null`, is `ModelFailed` (`unreadable`).
- An id without a tag is listed as `<id>:latest` (`listed_as`), as Ollama serves it; a tag follows the last `:` after the last `/`.

A chat is a POST to `<root>/api/chat` with:

- `model` and `messages`, each with its text as `content` and any images as base64 in `images`.
- `stream: true` and `truncate: false`, so a prompt that doesn't fit is refused with its counts instead of cut.
- Every setting in `options`: `max_tokens` as `num_predict`, then `temperature`, `top_p`, `seed`, `stop`, `top_k`, `min_p` and `repeat_penalty`, each only when set.
- With `allow_thinking=False`, `think: false`, unless the model is known not to think.
- No `shift`, `num_ctx` or `keep_alive`: a value other than the loaded model's would reload it, so the server's own settings decide.

The answer is read one JSON line at a time:

- A line's `message.content` and `message.thinking` are passed on as a piece. The adapter passes on a `<think>` block written into the content as it is; the gateway takes it out.
- An answer ends well only with a line that says `done: true`, which gives the finish reason and the prompt and completion token counts; without one it is `ModelFailed` (`ended`). Nothing after it is read.
- A line with an `error` fails the answer with what its text means as a refusal at status 200.
- Leaving a chat early closes the request.

An embedding is a POST to `<root>/api/embed` with `model`, `input` and `truncate: false`, which refuses an over-long text. The answer has no index, so the vectors are taken in the texts' order and their number must be the texts' (`unreadable` otherwise). `prompt_eval_count` goes back with them as the prompt tokens. As over the OpenAI-compatible API, a vector that is not one is `unreadable`, and none is scaled or compared in length.

## Tests

```
uv run pytest core/models -m "not modelserver"
just test-modelserver -k chat     # by hand, against a real model server
```

No test in `just check` or CI calls a real model: there the chat's and embeddings' tests play a server of each kind with a stand-in transport and record into a SQLite ledger, and the client's tests run a small HTTP server on 127.0.0.1 where a stand-in transport can't show the behaviour.

The `modelserver` tests (`tests/test_live.py`) run the gateway against a real server, by hand only ([how](../../docs/architecture/models.md#live-tests)). The server and the model ids come from `FOURCE_TEST_MODEL_URL`, `FOURCE_TEST_MODEL_KEY` (when the server wants a key), `FOURCE_TEST_MODEL_CHAT` (a model that reads text only), `FOURCE_TEST_MODEL_EMBED` and `FOURCE_TEST_MODEL_VISION`, never from a tracked file. Each test's name says which model or server it needs (`-k chat`, `-k embed`, `-k vision`, and `-k ollama` for the check only Ollama needs), and a selected test that lacks its server or model fails, never skips.
