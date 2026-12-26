---
title: "Model gateway"
type: adr
status: planned
owner: R1
updated: 2026-12-26
covers: []
tags: [4ce, adr]
number: 45
decision_status: proposed
superseded_by: null
---

# ADR-0045: Model gateway

## Context

Master plan §7.6 gives every model call one internal interface (`complete`, `stream`, `embed`, and later `rerank`, `vision`, `transcribe`) with adapters behind it; §6.3 names llama.cpp's server (the appliance default), vLLM (the server profile) and Ollama (development), all through OpenAI-compatible HTTP. In development the model server is Bionic, which serves LM Studio's API at `http://localhost:1234/v1`. On 2026-11-07 the project lead asked for the best results whichever server runs: llama.cpp, Ollama, vLLM, LM Studio (`lms`) or Bionic, and correct results on any other OpenAI-compatible server. These servers differ in what matters: the names of sampling fields, the switch for thinking and where its text arrives, where the effective context is read, whether an over-long prompt is refused or silently cut (Ollama's `/v1` cuts it and answers wrongly with HTTP 200), how streams end and report errors, which image types decode, and what their error statuses mean. Every call is evidence (§6.1 principle 6, Appendix B's `model.call`), model output is untrusted (§8.1), error messages never echo document content (§8.2 rule 9), and nothing may phone home (§6.1 principle 10). The registry and hardware profiles (WP-MD-02), the router (WP-MD-03) and structured outputs (WP-PS-03) build on this.

## Decision

1. **A `core/models` package** owns the gateway, the request and result types, the server profiles and the adapters, beside `fource.storage` under `fource.server`.
2. **One gateway:** `complete`, `stream` and `embed` take the caller's organisation session, a request and the actor; `models()` lists what the server serves, with each model's context and capabilities as the server reports them; `ping()` is health's one cheap question. Vision is `complete` with images. Rerank and transcription come with the work packages that need them.
3. **Server kinds, detected or set:** `FOURCE_MODEL_SERVER_KIND` is `auto` (detected on the first call with GET requests only, each kind recognised by two signals that agree), `llamacpp`, `ollama`, `vllm`, `lmstudio` (LM Studio and Bionic) or `generic`. What differs per kind is one row of a profile table, not a class. Two wire adapters: the OpenAI-compatible API for every kind but Ollama, and Ollama's native API (`/api/chat`, `/api/embed`), because its `/v1` cuts over-long input silently and ignores the fields that would prevent it. This departs from §6.3's "all through OpenAI-compatible HTTP" (decided by the project lead on 2026-11-13); `generic` still reaches any server's `/v1`.
4. **Explicit requests:** `max_tokens` is required and always sent; temperature, top-p, top-k, min-p, the repetition penalty, the seed and stop strings are sent under each server's own name, only where the server is known to apply them, and the ones it can't are recorded as not applied. Nothing else is sent. Every value is checked when the request is built.
5. **Thinking apart from the answer:** read from each server's field (or a leading `<think>` block) into its own place; `allow_thinking=False` sends each server's switch, and the answer says when it didn't take.
6. **No silent truncation:** the gateway never asks a server to truncate (Ollama gets `truncate: false`), reads each model's real context where the server reports it, maps every server's refusal to `model_context_exceeded`, and, where a server may cut a prompt or shift its context silently, refuses the answer when the reported counts show it (fewer prompt tokens than one per 8 bytes of text, or more tokens than the context). Embedding inputs are refused by llama.cpp, Ollama and vLLM; on other servers callers keep each text below the model's context.
7. **A `model.call` entry for every call that returns,** appended in the caller's session after the answer: the SHA-256 of the canonical request (the requested model, messages with each image as its own SHA-256, the settings that were set; the ledger's canonical form, with floats as Python writes them, which is not RFC 8785 for floats) and of the answer's text without its thinking (or of the vectors), with the operation, the requested model, the server kind, 4CE's finish reason (`stop`, `length`, `stopped` or `other`), the token counts and whether the server reported them or 4CE estimated them, the duration, and the settings that were not applied. The same request and answer hash alike on every server. A stream is recorded when its block ends, also when the caller stopped early; its text is provisional until then. A failed call writes nothing and is logged.
8. **Time limits:** a stream's first event and every gap must come within `FOURCE_MODEL_TIMEOUT_SECONDS` (300; keep-alive lines are not progress), so a long answer that keeps coming is never cut; an embedding request must finish within it. **Load waits:** llama.cpp's `503 Loading model` is waited out by polling its model list once a second, then sending once. **Retries:** at most two, only before anything was received (a refused connection, 429, 503, llama.cpp's shared context pool running out), after 0.5 s and 1 s, honouring a `Retry-After` of up to 5 s. **A concurrency limit** per process (`FOURCE_MODEL_CONCURRENCY`, 4). **Cancellation** closes the HTTP response, so the server stops generating.
9. **Errors:** `model_unavailable` (503: off, unreachable, the key refused, loading or busy after the waits), `model_timeout` (504), `model_failed` (502: any other answer), `model_context_exceeded` (413: the input doesn't fit; callers split it or pick a longer context) and `model_unsupported` (503: the model is not served, has no name, would be served from elsewhere, or can't do what was asked; an administrator must act). Each carries a reason. The server's text is matched, never copied: it can echo the prompt.
10. **Privacy and egress:** logs carry one line per call (the operation, the model, the server kind, the outcome and the milliseconds) and one per retry, never content, the URL, the key or a server's or HTTP library's error text; the `httpx` and `httpcore` loggers stay at WARNING, because below it they write the URL, host and port. The client ignores proxy and certificate settings from the environment, follows no redirect, caps what it reads and sends images only as data, never as URLs a server would fetch. No request goes for a model the server would forward to another host (Ollama's cloud and remote models). Only `fource.models` imports httpx.
11. **Health** reports `models` as `ok`, `unavailable` or `off` after one request of at most 3 s, and never answers 503 because of it: a stopped model server doesn't stop the rest of 4CE.
12. **How it grows:** WP-MD-02's registry maps roles and capabilities to a server name and a model id and gives the gateway one server per configured name (the entry then records it); WP-MD-03's router picks the pair per request, falls back on `model_unavailable` and `model_unsupported`, and adds the exact context guard before sending (ADR-0005); WP-PS-03 adds structured outputs as profile rows. None of them changes the request types or the entry.

## Alternatives considered

| Option | Why not |
| --- | --- |
| A vendor SDK | Brings its own HTTP stack, defaults and telemetry settings for one endpoint shape |
| One adapter class per server | Most differences are field names, switches and texts; a table keeps them side by side and testable, and a sixth server is a row |
| Ollama through its `/v1` route | Cuts over-long prompts and embedding inputs silently with HTTP 200, can't be sent the fields that stop it, and ignores top-k, min-p and the repetition penalty |
| Asking Ollama for a context size per request | Reloads the model whenever the value differs from the loaded one (tens of seconds on a small machine); operators set it once on the server |
| A tokenizer in the gateway | Exact counts need the model's own tokenizer; servers that refuse do so exactly, and the guard before sending is ADR-0005's (WP-MD-03) |
| Recording each call in a transaction of its own | Contends with the caller for the organisation's ledger head (a deadlock when the caller already appended) |
| Hashing the raw HTTP bodies | Ties the evidence to one adapter's wire format; canonical requests compare across servers |
| Retrying after a timeout or a broken stream | Doubles GPU work for an answer that may still be coming |
| Health 503 when the model server is down | Orchestrators would restart a server that is working |

## Consequences

- Runs, ingest and evidence reading call one gateway; adding a server is a profile row, a cloud connector (§7.22) a new adapter, not new call sites.
- Each server works at its best when started as `docs/architecture/models.md` says (names for models, separated reasoning, contexts and parallel slots set, Ollama's cloud off).
- A by-hand `modelserver` test marker runs the gateway against real servers; every other test plays the server with a fake.
- Known limits: a call the server received but that failed has no entry; LM Studio and other servers give no sign of a cut embedding input; text denser than 8 bytes a token could be refused as cut; the gateway's concurrency limit is per process; one server.

## Status

Proposed on 2026-11-13 for WP-MD-01 (first drafted 2026-11-01; redesigned for the project lead's request of 2026-11-07, and Ollama's native API decided by the project lead on 2026-11-13). To be confirmed by R1.
