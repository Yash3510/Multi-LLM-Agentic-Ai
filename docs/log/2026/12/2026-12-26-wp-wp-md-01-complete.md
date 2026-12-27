---
title: "Model gateway: a chat's whole answer and its model.call entry"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-complete
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, core/ledger, docs]
tags: [4ce, log, models]
---

# Model gateway: a chat's whole answer and its model.call entry

## What changed

[`core/models`](../../../../core/models/README.md#a-chat)' gateway makes its first call, `complete(session, request, actor=)`: it sends a `ChatRequest` and gives back the whole answer as a `ChatResult`.

- **Reading:** the answer is read as a stream to its ending. A model id that the server does not list is refused before anything is sent (`not_served`).
- **Counts:** the server's own token counts, or else an estimate that is marked as one.
- **Evidence:** once the answer has arrived, one `model.call` entry goes into the caller's session, with the SHA-256 of the request, the SHA-256 of the answer's text without its thinking, and refs that hold no content. A failed call records nothing. Either way one INFO line is logged.
- **The hash** is public as `chat_inputs(request)`, so whoever holds a request can recompute what an entry holds.
- **The ledger** gains the entry type `model.call` (`EntryType.MODEL_CALL`), with no migration.
- **A server text that UTF-8 cannot hold,** half of a surrogate pair escaped on its own, is now refused as `model_failed` (`unreadable`).

Nothing in 4CE builds a gateway or makes this call yet.

## Why

WP-MD-01, the model gateway, twelfth branch, stacked on [`wp/WP-MD-01-gateway`](2026-12-26-wp-wp-md-01-gateway.md). Every later use of a model is to go through this call, and every call that returns is to leave evidence.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commits `5146dab` and `8d75050`. The plan lists no fix for this part. Changed while porting:

- The tests of the request's hash and of `complete()`, with their database fixture and stand-in servers, are commits of their own, each before its code.
- **A fix the prototype does not have** (`06277046`): an answer holding a lone surrogate, such as `\ud83d`, parsed and then made `complete()` raise `UnicodeEncodeError`, with no log line and no entry. `parse_object` now refuses it.
- The gateway's docstrings say that it sends a chat (`956e62d3`), and the ledger's page has the commas its two lists needed (`52a2e093`).
- The README has a section for a chat, with the limits of this branch, and `ledger.md`, `overview.md` and `repository.md` say what is built now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/gateway.py` | `complete()`, `chat_inputs` and the `model.call` entry |
| `core/models/src/fource/models/streams.py` | `parse_object` refuses text UTF-8 cannot hold |
| `core/models/src/fource/models/__init__.py` | exports `chat_inputs` |
| `core/ledger/src/fource/ledger/chain.py` | `EntryType.MODEL_CALL` |
| `core/models/tests/test_chat.py` | new: the hash, a recorded chat, a failed one and a broken answer |
| `core/models/tests/conftest.py` | a SQLite database with the ledger's tables and two organisations |
| `core/models/tests/test_streams.py` | a lone surrogate is refused and a whole pair is read |
| `core/models/README.md` | what a chat does and does not do yet |
| `docs/architecture/ledger.md` | the `model.call` entry and what it holds |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package answers a chat and records it |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of each part were committed before its code and failed first: the hash's with no `chat_inputs` to import, the two of `complete()` with no such attribute on `Gateway` (2 failed, 228 passed). The tests of the surrogate fix were written before it and failed too (3 failed, 22 passed): the chat with `UnicodeEncodeError`, and two lines of JSON by not being refused. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 233 passed, 227 before this branch.

The code was broken on purpose, one rule at a time, each then restored: `allow_thinking` left out of the hash, the thinking hashed with the answer, unset settings put into the hash, the server's error text put into the log line and the reported counts ignored. Each of those failed a test.

A review before pushing compared the branch with the prototype, file by file. It found the surrogate crash, two docstrings that still described the gateway without `complete()` and two missing commas, all changed. It also broke three rules at once, the refusal of an unlisted id, the estimate and the ref for settings not applied, and every test still passed: the first of the limits below.

Then, at `52a2e093`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 349 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 158 files scanned, 5 bundled services checked.
- `test`: 1246 passed, 111 deselected in 208 s. The deselected ones include the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: 101 passed in 2.4 min (49 desktop, 49 tablet, 3 server).
- `pytest -m postgres`, what `just test-postgres` runs: 58 passed in 50 s against a local PostgreSQL 18. They are the server's tests, and none of them records a `model.call` entry: the chat's tests record it on SQLite. An earlier run at the same commit had 57 passed and 1 failed, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, a jobs test that [has failed now and then before](2026-12-25-wp-wp-id-02-signup-switch.md) and that this branch does not touch. It passed in three runs alone and in a whole run straight after.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eleven earlier gateway branches and this one, at `52a2e093`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `52a2e093` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves, for a chat's whole answer, its point 2 (`complete` takes the caller's session, a request and the actor), point 6 (an unlisted model is not sent to), point 7 (the `model.call` entry), point 9 (the call ends with a `ModelError`) and point 10 (one log line per call, never content).
- **A new ledger entry type,** `model.call`, which holds hashes and ids and no content. The project lead approved it with the design (its D19) in November, as AGENTS.md section 13 asks.
- **One behaviour differs from the prototype:** a server text that UTF-8 cannot hold is now refused as `model_failed` instead of raising `UnicodeEncodeError`. It is refused wherever it stands, in an answer, a list or an error event, so such an error event is no longer classed by its text. A character split into its two halves across two pieces of a stream is refused too; before, it raised the same error. The fix is one commit, `06277046`, and can be reverted on its own.

## Docs updated

`core/models/README.md`, `docs/architecture/ledger.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- No test on this branch pins the refusal of an unlisted id, the estimated counts or the `unapplied` ref. The plan puts those tests on the next branch.
- The request and its answer have no time limit yet: a server that accepts a chat and never answers, or stops part way, holds `complete()`.
- A list up to a minute old is not asked for again when the id is missing, so a model added within that minute is refused.
- The concurrency cap is made, and a chat does not take it yet.
- The jobs test above fails now and then on PostgreSQL.
- The branch is over the 400 changed lines AGENTS.md gives a pull request, about half of them tests.
- ADR-0045 waits on R1.
