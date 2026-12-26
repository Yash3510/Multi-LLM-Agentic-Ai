---
title: "Model gateway: streamed answers, time limits and the cap"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-streaming
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: streamed answers, time limits and the cap

## What changed

[`core/models`](../../../../core/models/README.md#streamed-answers)' gateway now has `stream()`, and both it and `complete()` are held to a time limit and a cap on chats in flight.

- **Streaming:** `stream(session, request, actor=)` gives a `ChatStream` whose pieces arrive as the server writes them. The text is provisional until the block ends without an error. Then the call is recorded as a `model.call` entry with the operation `chat.stream`, also when the block was left early (`stopped`). A stream that failed records nothing, even when the caller caught the error.
- **Time limits:** `FOURCE_MODEL_TIMEOUT_SECONDS` limits the wait for the first piece and each gap after it, never the whole answer. Only text or thinking is progress, and the time a caller takes over a piece does not count. Past the limit the call is `ModelTimeout`.
- **The cap:** a gateway holds at most `FOURCE_MODEL_CONCURRENCY` chats in flight. Waiting for a place counts against the limit.
- **Cancellation,** and leaving a stream early, close the answer, so the server stops writing.

Nothing in 4CE builds a gateway or makes these calls yet.

## Why

WP-MD-01, the model gateway, fourteenth branch, stacked on [`wp/WP-MD-01-answer-checks`](2026-12-26-wp-wp-md-01-answer-checks.md). A caller that shows an answer as it is written needs it piece by piece, a server that has gone quiet is not to hold a call for ever, and no more chats than configured are to be in flight at once.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commits `0c62f22`, `b96332f` and `d40771b`. The plan lists no fix for this part. Changed while porting:

- The tests of each part are commits of their own, each before its code.
- The module's and the `Gateway`'s docstrings are reworded and cite ADR-0045. The trunk's one-line import in `__init__.py` stays, with `ChatStream` added to it.
- The package's README, the ledger's page, the map and the repository page say what the gateway does now.
- The tests have cases the prototype does not: the first piece gets only what the set-up left of the limit, thinking is progress, a slow reader is not cut, a failed call gives its place back and a stream writes one log line. One test also checks `stream.error`.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/gateway.py` | `ChatStream` and `stream()`, the time limit on each wait and the cap |
| `core/models/src/fource/models/__init__.py` | exports `ChatStream` |
| `core/models/tests/test_chat.py` | streams, their failures, the time limits, the cap and cancellation |
| `core/models/README.md` | streamed answers, time limits and the cap, and which streams write a log line |
| `docs/architecture/ledger.md` | the `chat.stream` operation and the `stopped` finish reason |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | what `core/models` holds |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Each part's tests were committed before its code and failed first: the first two stream tests 2 failed and 269 passed (no `stream` yet), with the failure cases 6 and 269, the time limits 3 and 278, the cap 4 and 280 (the three time limit tests still among them). The tests that an answer which keeps coming, thinking or a slow reader is not cut, that a failed call gives its place back and that a cancelled call records nothing passed before the limits' code, and were meant to. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 284 passed, 269 before this branch. The tests of `test_chat.py`, several of which depend on timing, passed five more times in a row.

`gateway.py` was broken on purpose 13 times, one rule at a time, each then restored: among them a failed stream recorded, a block that raises recorded, no limit, a reader's time counted, no cap and a place given back too early. Each failed a test. A first version of the reader's time break changed nothing that could be seen; the second failed the slow reader's test.

A one-off script, not in the repository, ran the gateway over a real socket against a stand-in server on `127.0.0.1`, with a 0.6 s limit. A server that sent only keep-alives and one that sent nothing each ended as `ModelTimeout` after about 0.6 s. A stream left after three pieces was recorded as `chat.stream`, `stopped`, with estimated counts. In all three cases the server found the client gone.

A review before pushing compared the branch with the prototype and broke the code itself three ways, each of which failed a test. It found that the README promised a log line for every call that fails with a `ModelError`, while a stream's line follows how its block ends. The README now says which streams write one (`6282b469`); the code is unchanged.

Then, at `6282b469`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 351 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 158 files scanned, 5 bundled services checked.
- `test`: 1297 passed, 111 deselected in 196 s. The deselected ones include the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- The PostgreSQL, Redis and MinIO tests did not run: this branch changes no database, Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the thirteen earlier gateway branches and this one, at `6282b469`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `6282b469` adds only this entry and the log index's row. No test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves its point 2 (`stream` takes the caller's session, a request and the actor), point 7 (a stream is recorded when its block ends, also when the caller stopped early), point 8 (the limit on the first piece and every gap, keep-alives not progress, the concurrency limit, and cancellation closing the response) and, of point 9, `model_timeout`.
- None new.

## Docs updated

`core/models/README.md`, `docs/architecture/ledger.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- A stream whose block raises an error that is not a `ModelError` writes no log line, even if the stream had failed, and a `ModelError` raised by other code in the block is logged as the call's.
- A block of thinking that the model's template opened stays in a streamed answer's text, and in its hash; `unapplied` only names `thinking`.
- A stream left early has estimated counts, and no check for a cut or shifted answer.
- The limit is on each wait: a server that keeps sending a piece just inside it holds the call, and its place under the cap, for as long as it goes on.
- The cap is one gateway's own. `models()` and `ping()` are not held to it, and the gateway still sends no embedding.
- The branch is over the 400 changed lines AGENTS.md gives a pull request: 438 before this entry, 270 of them tests.
- ADR-0045 waits on R1.
