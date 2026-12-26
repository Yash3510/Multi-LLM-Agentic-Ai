---
title: "Model gateway: chat, model list and embeddings over Ollama's own API"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-ollama
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: chat, model list and embeddings over Ollama's own API

## What changed

[`core/models`](../../../../core/models/README.md) gains its second adapter, `ollama_api.py`, internal to the package: Ollama through its own API.

- **The list** is `/api/tags` and `/api/ps`, read into one record per model: vision, embedding and thinking from the model's `capabilities`, and the embedding length. The context a request gets is known only for a loaded model, from `/api/ps`, never the trained length. A model Ollama would run on another host is left out of the models and its id is kept apart.
- **A chat** is a POST to `/api/chat` with `truncate: false`, every setting in `options`, images as base64 and `think: false` when thinking is switched off, unless the model is known not to think. No `shift`, `num_ctx` or `keep_alive` is sent. The answer is read one JSON line at a time and ends well only with a line that says `done: true`.
- **An embedding** is a POST to `/api/embed` with `truncate: false`. The vectors are taken in the texts' order, and their number must be the texts'.

Nothing asks for a list or sends a chat or an embedding yet: no call reaches a server.

## Why

WP-MD-01, the model gateway, tenth branch, stacked on [`wp/WP-MD-01-openai-lists`](2026-12-26-wp-wp-md-01-openai-lists.md). Ollama's OpenAI-compatible routes cut an over-long prompt or embedding input without saying so, and its own API refuses it instead.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commits `d99c7f6` and `246614a`. `ollama_api.py` is the prototype's, unchanged, and `test_ollama_api.py` is the prototype's file with cases added. The plan lists no fix for this part, and no behaviour differs from the prototype. Changed while porting:

- The tests of the list, the chat's body, the answers and the embeddings are commits of their own, each before its code.
- Cases for what counts as another host (`remote_model` alone, a `-cloud` tag in capitals, a model named `cloud` with no tag, a registry's port before a name ending in `-cloud`) and for odd lists (`models` that is `null` or not a list, a row without a `name`, a status other than 200) (`09503a4c`).
- The README has a section for Ollama's API, and `overview.md` and `repository.md` say what the package holds now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/ollama_api.py` | new: the model list, chats and embeddings over Ollama's API |
| `core/models/tests/test_ollama_api.py` | new: their tests |
| `core/models/README.md` | what is sent, what is read and what is refused |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package speaks Ollama's own API too |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of each part were committed before its code and failed first: the list with no module `fource.models.ollama_api`, the chat's body with no `chat_body` to import, the answers with no attribute `chat` (4 failed, 6 passed) and the embeddings with no `embed` (1 failed, 10 passed). The cases of `09503a4c` came after the code, pin what it already did and were checked by breaking it. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 210 passed, 194 before this branch; the 16 new ones are `test_ollama_api.py`'s.

The code was broken on purpose, one rule at a time, each then restored: `remote_model`, the `/` and colon guards of the cloud tag and its lower-casing, a `null` list, a non-200 status, a row without a name, the vector count, the `done` line and `truncate`. Each of those failed at least one test.

A review before pushing compared the branch with the prototype, ran each test commit on its own snapshot and broke the code again. The one break no test caught was removing the chat's own `events.aclose()`, which changes nothing a server sees, since the client closes the response anyway. It found nothing to change on this branch and noted one thing, the first of the limits below.

Then, at `ec52a961`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 344 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 155 files scanned, 5 bundled services checked.
- `test`: 1223 passed, 111 deselected in 175 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the nine earlier gateway branches and this one, at `ec52a961`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `ec52a961` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves, for Ollama, its point 2 (each model's context and capabilities as the server reports them, and embeddings), point 3 (Ollama's own API, not its `/v1`), point 4 (settings under the server's own names), point 5 (thinking apart from the answer, and Ollama's switch for it), point 6 (no truncation, and the context from where the server reports it) and, of point 10, telling apart the models Ollama would send to another host.

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- A list row with no `capabilities` field reads vision, embedding and thinking as no, not as unknown, as the prototype does. The design says that where vision is unknown, the server's refusal decides. Once the gateway's checks before sending are on the stack, such a model would have images refused as `no_vision` and embeddings as `no_embeddings` before anything is sent. To be decided before then: read a missing field as unknown, or keep it and record why.
- Nothing uses this adapter yet: the gateway comes on a later branch.
- A model Ollama would send to another host is only kept apart: nothing refuses it yet.
- Vectors are passed on as the server sent them: they are not scaled, and their lengths are not compared.
- The field names and the lists' shapes are the prototype's, and no server was asked on this branch.
- The branch is over the 400 changed lines AGENTS.md gives a pull request, about half of them tests.
- ADR-0045 waits on R1.
