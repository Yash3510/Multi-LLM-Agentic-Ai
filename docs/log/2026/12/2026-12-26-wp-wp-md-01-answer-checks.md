---
title: "Model gateway: refusals before sending, and the checks after an answer"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-answer-checks
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: refusals before sending, and the checks after an answer

## What changed

[`core/models`](../../../../core/models/README.md#a-chat)' `complete()` now gives the same answer whichever server wrote it, refuses what it can't serve before anything is sent, and drops an answer the server's counts show was cut or shifted.

- **Thinking:** a `<think>` block written into the answer's text, one the model's template opened included, is taken out and given as the thinking. Thinking that arrives although switched off is named as not applied.
- **Before sending:** an id the list doesn't hold, even fetched again (`not_served`), a model Ollama would run on another host (`remote`), a chat to an embedding model (`no_chat`), images to a model without vision (`no_vision`) and an image of a type the server's kind doesn't take (`image_type`) are refused as `ModelUnsupported`.
- **A 404** from LM Studio or a generic server is `not_served` only if a fresh list no longer has the id; otherwise the call has failed.
- **After the answer,** only for the server kinds that can do it without refusing: fewer prompt tokens than one per 8 bytes of text (`cut`), or more tokens in all than the model's context (`shifted`), is `ModelContextExceeded`, and nothing is recorded.

Nothing in 4CE builds a gateway or makes this call yet.

## Why

WP-MD-01, the model gateway, thirteenth branch, stacked on [`wp/WP-MD-01-complete`](2026-12-26-wp-wp-md-01-complete.md). One request is to mean the same on every server, what a model can't do is to be said before text leaves for it, and a silently cut or shifted answer is not to be returned or recorded as if it were whole.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commits `3bd8d65` and `8236ba7`. The plan lists no fix for this part. Changed while porting:

- The tests of each part are commits of their own, each before its code.
- The gateway's docstrings cite ADR-0045. The trunk's `transport` argument of `open_gateway` and its test of half a surrogate pair stay, neither of them in the prototype.
- The package's README says what a chat refuses and checks now.
- The tests have cases the prototype does not (`9d368845`, `79f01f79`): which refusals are checked against the list, and the edges of the checks.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/gateway.py` | thinking taken out, the refusals before sending, the 404 recheck and the checks after an answer |
| `core/models/tests/test_chat.py` | every server read alike, each refusal, the 404, the floor and the context |
| `core/models/README.md` | what a chat refuses and checks |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Each part's tests were committed before its code and failed first: reading answers alike 3 failed and 245 passed, the refusals before sending 6 and 249, the cut and shifted answers 3 and 257, the 404 2 and 260. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 269 passed, 233 before this branch.

With the floor run on every server kind, two cases failed. A review before pushing compared the branch with the prototype, ran each commit's code against its tests, and broke the code on purpose, restoring it each time. Not holding the answer, not checking its last event, checking zero counts and refusing a chat when the list doesn't say whether the model embeds each failed a test. Some other breaks failed none: the two guards of the 404 recheck removed, the shift check run on every kind, an image refused when the list says nothing about vision, thinking named twice, and counts exactly at the floor or the context dropped. The tests of the last two commits were added for them, and each of those breaks now fails one.

Then, at `79f01f79`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 350 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 158 files scanned, 5 bundled services checked.
- `test`: 1282 passed, 111 deselected in 186 s. The deselected ones include the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- The PostgreSQL, Redis and MinIO tests did not run: this branch changes no database, Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the twelve earlier gateway branches and this one, at `79f01f79`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `79f01f79` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves, for a chat's whole answer, its point 5 (thinking apart from the answer), point 6 (no silent truncation), point 9 (`model_unsupported` and `model_context_exceeded`) and, of point 10, that no request goes for a model the server would forward to another host.
- None new.

## Docs updated

`core/models/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The floor is a rough measure. A cut that still leaves one prompt token per 8 bytes of text passes, and on LM Studio and generic servers a text that takes more than 8 bytes a token could be refused although it was not cut. Image tokens count in the prompt and images do not count in the text, so a request with images is checked more loosely.
- The check on the context needs the model's context: an Ollama model that was not loaded when the list was read has none, so its answer is not checked for a shift. Neither check is made when the server reports no counts.
- The request and its answer have no time limit yet, and a chat does not take the concurrency cap.
- The gateway still gives no streamed answer and sends no embedding.
- The branch is over the 400 changed lines AGENTS.md gives a pull request: 441 before this entry, 308 of them tests.
- ADR-0045 waits on R1.
