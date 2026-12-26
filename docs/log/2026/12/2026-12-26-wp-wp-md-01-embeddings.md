---
title: "Model gateway: embeddings"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-embeddings
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: embeddings

## What changed

[`core/models`](../../../../core/models/README.md#embeddings)' gateway now has `embed()`, and two more public names, `embed_inputs` and `vectors_sha256`.

- **Batches:** the texts of an `EmbedRequest` go 32 to a request, one request after another, and come back as one vector each, in the order of the texts, scaled to unit length.
- **Vectors that can't be trusted** end the call as `ModelFailed` (`unreadable`): two lengths in one call, a length other than the list's, an all-zero vector, or one whose length a float can't hold in full precision.
- **Refused before sending:** a model its list says gives no embeddings (`no_embeddings`).
- **Limits:** each batch has the time limit to itself and takes a place under the cap, which chats and embedding batches now share. The call as a whole has no limit.
- **The record:** a call that ends well adds one `model.call` entry with the operation `embed`, holding the SHA-256 of the request and of the scaled vectors. A call that fails records nothing.

Nothing in 4CE builds a gateway or makes this call yet.

## Why

WP-MD-01, the model gateway, fifteenth branch, stacked on [`wp/WP-MD-01-streaming`](2026-12-26-wp-wp-md-01-streaming.md). An index is filled with many texts at once, its vectors have to be comparable with each other, and whoever holds the texts and the vectors must be able to check them against the ledger.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `5c41ca5`. The plan lists no fix for this part, but porting it turned up two:

- **A vector's length is measured without squaring its numbers** (`0874fbd6`, `math.hypot`). The prototype's sum of squares raised a bare `OverflowError`, not a `ModelError`, for very large numbers, and refused a good vector of very small ones.
- **A subnormal length is refused** (`059c0437`). Such a length is rounded so coarsely that dividing by it gave back vectors up to an eighth longer than one.

Also changed while porting:

- The prototype's tests, their eight cases unchanged, are committed before the code.
- Eleven cases are new: the form of the two hashes, the time limit for each batch and past it, the cap with the wait counted, one batch without a token count, a 404 for a model still listed, the log line, very small and very large numbers, and lengths a float can't hold.
- The module's and the `Gateway`'s docstrings are reworded and cite ADR-0045.
- The package's README, the ledger's page, the map and the repository page say what the gateway does now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/gateway.py` | `embed()`, the check and scaling of its vectors and the two hashes |
| `core/models/src/fource/models/__init__.py` | exports `embed_inputs` and `vectors_sha256` |
| `core/models/tests/test_embed.py` | new: the tests of the embedding call |
| `core/models/README.md` | embeddings, their hashes, limits and log line, and the shared cap |
| `docs/architecture/ledger.md` | the `embed` operation, its hashes and its refs |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | what `core/models` holds |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code and failed first: with no `embed_inputs` to import, `test_embed.py` failed at collection. The cases of very small and large numbers then failed against the ported code (2 failed, 16 passed), and the case of a subnormal length failed before its fix (1 failed, 18 passed). The test of the two hashes' form was written after the code and passed at once; breaking each form made it fail.

`uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 303 passed, 284 before this branch; the 19 new ones are `test_embed.py`'s. That file, some of whose tests depend on timing, passed three more times in a row.

The code was broken on purpose, one rule at a time, each then restored: among them another batch size, vectors not scaled, lengths not compared, the list's length ignored, a zero vector or an infinite length kept, no capability refusal, a zero count taken as a report, one deadline for the whole call, no time limit, no cap, the wait not counted, a 404 not checked against the list, and no log line for a failed or for a successful call. Each failed a test.

A review before pushing compared the branch with the prototype and broke the code itself, moving the wait for a place out of the time limit, which failed the wait test. It found two small things, both changed: a comma missing from a sentence of the map and the repository page (`988b354b`), and the subnormal length above (`0f23f25d`, `059c0437`).

Then, at `988b354b`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 353 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 159 files scanned, 5 bundled services checked.
- `test`: 1316 passed, 111 deselected in 203 s. The deselected ones include the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- The PostgreSQL, Redis and MinIO tests did not run: this branch changes no database, Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the fourteen earlier gateway branches and this one, at `988b354b`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `988b354b` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves its point 2 (`embed` takes the caller's session, a request and the actor), point 6 (llama.cpp, Ollama and vLLM refuse an over-long input; on other servers the caller keeps each text below the model's context), point 7 (the entry hashes the request and the vectors), point 8 (the time limit for an embedding request, and the concurrency limit) and, of point 9, `model_unsupported` and `model_failed`.
- None new.

## Docs updated

`core/models/README.md`, `docs/architecture/ledger.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The lists of llama.cpp, vLLM and generic servers don't say what a model is for, so a chat model is not refused before the texts are sent to it.
- LM Studio and generic servers document no refusal of an over-long text, and no check is made after an embedding.
- The call as a whole has no time limit: each batch has its own, and a server that answers each just inside it holds the call for all of them.
- Vector lengths are compared within one call only. The index that stores them has to check its own (WP-KN-02).
- The two hashes write numbers as Python does (`0.0`, `1e-07`), which differs from RFC 8785.
- The branch is over the 400 changed lines AGENTS.md gives a pull request: 505 before this entry, 348 of them tests.
- ADR-0045 waits on R1.
