---
title: "Model gateway: chat over the OpenAI-compatible API"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-openai
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: chat over the OpenAI-compatible API

## What changed

`openai_api.py`, internal to [`core/models`](../../../../core/models/README.md): chat over the route that llama.cpp's server, vLLM, LM Studio, Bionic and other OpenAI-compatible servers share.

- **The request** is built from the kind's profile row. It is always a stream that ends with its usage, and always carries `max_tokens`. Images go as data URLs. A setting the kind has no name for is not sent and is named as not applied, and so is thinking that can't be switched off.
- **The answer** is read as server-sent events into pieces of content and thinking, then one ending. It ends well only with a finish reason and `[DONE]`. An error event, or an event with a top-level `error`, fails it, also when `[DONE]` follows.
- **The ending** keeps a finish reason as `stop`, `length` or `other`, and a token count only when it is a whole number in range.
- Leaving a chat early closes the request.

`profiles.py` gains the two functions that pick a request's settings and thinking switch, and `streams.py` the finish reason, the counts and the types of a reply.

Nothing sends a chat yet: no call reaches a server.

## Why

WP-MD-01, the model gateway, eighth branch, stacked on [`wp/WP-MD-01-profiles`](2026-12-26-wp-wp-md-01-profiles.md). The servers name one setting differently and drop names they don't know, so each request is written in its server's own names and says what was left out. A stream can also stop or fail inside an HTTP 200, so how it ends decides whether the answer succeeded.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `50dc809`. `openai_api.py` is that commit's file, its changes to `profiles.py` and `streams.py` are applied as they were, and `test_openai_api.py` is its file with one case added. Changed while porting:

- A case for what no test held: the method, the URL and the body of the chat that is posted, and the reply's list of what was not applied (`4c8f17a2`).
- The port's tests are commits of their own, made before the code.
- The README has an "OpenAI-compatible chats" section, and `overview.md` and `repository.md` say what the package holds now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/openai_api.py` | new: the request, the answer reader and the chat |
| `core/models/src/fource/models/profiles.py` | the settings and the thinking switch of a request |
| `core/models/src/fource/models/streams.py` | the finish reason, the counts, and a reply's pieces and ending |
| `core/models/tests/test_openai_api.py` | new: their tests |
| `core/models/README.md` | the request, how an answer is read and when it fails |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package holds the OpenAI-compatible chat |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code. The request tests failed with no module `fource.models.openai_api`, and the first stream tests with no name `OpenAICompatible` in it. The tests of failing answers were committed before the reader too, and were not run on their own in a failing state. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 176 passed, 159 before this branch; the 17 new ones are `test_openai_api.py`'s.

Broken on purpose, one at a time, each then restored, each of these made at least one test of that file fail: a top-level `error` ignored, an end without `[DONE]` accepted, the `reasoning` field dropped, thinking that can't be switched off not reported, a setting with no name sent anyway, a model known not to think treated like any other, and, for the case added in `4c8f17a2`, another route, a reply that lists nothing as not applied and `stream: false`.

A review before pushing compared the branch with the prototype, found no bug, and noted two things both have:

- No test checked the chat's URL or body, or the reply's list: added (`4c8f17a2`).
- An event with `"error": null` fails a streamed answer: kept as the plan has it.

Then, at `4c8f17a2`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 339 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 152 files scanned, 5 bundled services checked.
- `test`: 1189 passed, 111 deselected in 178 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the seven earlier gateway branches and this one, at `4c8f17a2`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `4c8f17a2` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves its point 3 (one adapter for the OpenAI-compatible API, built from the profile rows), point 4 (`max_tokens` always sent, settings under each server's own names, the rest recorded as not applied) and, for this adapter, point 5 (thinking kept apart from the answer and switched off with each server's switch).

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing uses the chat yet: the gateway comes on a later branch, and Ollama's own API on another. The floor and shift checks are not made.
- A `<think>` block written into the content is passed on as it is: the splitter has no reader yet.
- Nothing is refused before sending: an image type the server's kind doesn't take is sent as it is.
- An event with a top-level `error` key fails the answer whatever its value, `null` too.
- The field names, the switches and the stream's shape are the prototype's, and no server was asked on this branch.
- The branch is over the 400 changed lines AGENTS.md gives a pull request, about half of them tests.
- ADR-0045 waits on R1.
