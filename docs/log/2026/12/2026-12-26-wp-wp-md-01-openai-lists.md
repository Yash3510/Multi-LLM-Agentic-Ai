---
title: "Model gateway: model lists and embeddings over the OpenAI-compatible API"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-openai-lists
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: model lists and embeddings over the OpenAI-compatible API

## What changed

The adapter in `openai_api.py`, internal to [`core/models`](../../../../core/models/README.md), gains a server's model list and embeddings.

- **The list** is `<base>/models`, read with GET requests only into one record per model: llama.cpp's context per request and, for a single instance, its vision from `/props`; vLLM's and a generic server's `max_model_len`; and for LM Studio the loaded instance's context, vision, embedding and thinking from its own list, `/api/v1/models`. What a server does not say stays unknown, apart from two facts of an LM Studio model, which the README names. A model named by a file path refuses the whole list.
- **An embedding** is a POST of the model and the texts only. The vectors are matched to the texts by `index` and kept only as finite numbers, with the prompt tokens the server reported.

`profiles.py` gains the `Catalogue` a list is read into, and `streams.py` the readers of a whole answer and of a vector.

Nothing asks for a list or an embedding yet: no call reaches a server.

## Why

WP-MD-01, the model gateway, ninth branch, stacked on [`wp/WP-MD-01-openai`](2026-12-26-wp-wp-md-01-openai.md). The gateway needs each model's real context before a call and what the model can do, and each server says that in its own place. A vector comes from the server, so it is checked like any other text of its answer.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commits `9455351` and `6c81b00`. The source changes are those two commits' changes, applied as a diff, so that the fixes the earlier branches made to `profiles.py` and `streams.py` stay. `test_openai_catalogue.py` is the prototype's file with cases added. Changed while porting:

- Cases for what no test held: an extra list the server does not have, an entry without a text `id` and a `data` that is not a list, an index no text has, the 501 that means no embeddings, and the size cap on a whole answer (`009c36f5`).
- Cases found by the review below (`869cb1cd`, `e96aee2d`).
- The port's tests are commits of their own.
- The README has sections for the lists and the embeddings, and `overview.md` and `repository.md` say what the package holds now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/openai_api.py` | the model list and the embeddings |
| `core/models/src/fource/models/profiles.py` | `Catalogue` |
| `core/models/src/fource/models/streams.py` | a whole answer and a vector |
| `core/models/tests/test_openai_catalogue.py` | new: their tests |
| `core/models/README.md` | where each fact comes from, and what is refused |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package reads model lists and embeddings |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of each part were committed before its code and failed first: the llama.cpp, vLLM and generic lists with no attribute `catalogue` (4 failed), LM Studio's list with its facts unknown (1 failed, 4 passed), and the embeddings with no `embed` (8 failed, 5 passed). The cases of `009c36f5` came after the code and were checked by breaking it. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 194 passed, 176 before this branch; the 18 new ones are `test_openai_catalogue.py`'s.

The code was broken on purpose in 22 ways, one at a time, each then restored. The prototype's 13 tests did not catch 6 of them: a non-200 extra list being parsed, a `data` that is not a list, an entry without a text `id`, an index past the texts, the embedding 501 and the size cap on a whole answer. With the added cases all 22 were caught.

A review before pushing compared the branch with the prototype, found no bug in the code and noted three things, all fixed:

- No test held LM Studio's order, a loaded instance's id before a model's key: swapping the two passed every test. A listed id that is both is now in the fixture, and fails with the order swapped (`869cb1cd`).
- Nothing tested an LM Studio model whose thinking can be switched off, or one with no reasoning (`e96aee2d`).
- The README said that what a server does not say stays unknown, without LM Studio's two exceptions (`b3b36638`).

Then, at `b3b36638`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 341 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 153 files scanned, 5 bundled services checked.
- `test`: 1207 passed, 111 deselected in 178 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`, run twice. The first run gave 100 passed and 1 failed: the desktop `/ui` test of `icons.spec.ts` timed out waiting for the network to go idle. The same commit run again gave 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eight earlier gateway branches and this one, at `b3b36638`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `b3b36638` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves, for the OpenAI-compatible API, its point 2 (each model's context and capabilities as the server reports them, and embeddings), point 6 (each model's real context is read where the server reports it) and point 9 (a model with no name is `model_unsupported`).

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing uses the lists or the embeddings yet: the gateway comes on a later branch, and Ollama's own API on another.
- Of these servers only LM Studio's list says that a model is an embedding model; llama.cpp's, vLLM's and a generic server's leave it unknown.
- Vectors are passed on as the server sent them: they are not scaled, and their lengths are not compared.
- The field names and the lists' shapes are the prototype's, and no server was asked on this branch.
- The branch is over the 400 changed lines AGENTS.md gives a pull request, about half of them tests.
- ADR-0045 waits on R1.
