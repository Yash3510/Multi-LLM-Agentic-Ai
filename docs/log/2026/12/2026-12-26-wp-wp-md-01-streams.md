---
title: "Model gateway: reading streamed answers"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-streams
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: reading streamed answers

## What changed

`streams.py`, internal to [`core/models`](../../../../core/models/README.md): what the adapters are to read a server's answers with.

- **Lines** of a body end in LF, CRLF or CR, also when a CRLF is split between two reads. A line over 1 MiB, or a body over 64 MiB, is `ModelFailed` (`too_large`).
- **Server-sent events:** the data lines of one event are joined, an `event: error` is marked, a comment line (a keep-alive) is reported apart from the events, and a last event without its blank line is still read.
- **JSON lines,** as Ollama's own API streams: one object per line, blank lines skipped. A line that is no JSON object, holds a `NaN`, `Infinity` or `-Infinity` literal, or is nested too deep to read is `ModelFailed` (`unreadable`).
- **Thinking written into the answer:** `ThinkSplitter` takes out a `<think>` block at the very start, also when a tag arrives in pieces. A block never closed is all thinking, and a later `<think>` is left alone. A `</think>` that comes first (the server's template opened the block) splits off the thinking when the whole answer is held; passed on as it comes, the answer stays as it is and `late_close` says so.

These are readers only: nothing connects to a server or calls a model yet.

## Why

WP-MD-01, the model gateway, fourth branch, stacked on [`wp/WP-MD-01-results`](2026-12-26-wp-wp-md-01-results.md). Every server's answers go through these readers, so the formats are read in one place, with limits, before any adapter exists.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `86029e3`. Changed while porting:

- An answer of nothing but the opening `<think>` tag is now thinking, an unclosed block like any other (`236f4b87`). The prototype returned it as answer text, so an answer cut right after the tag came out as the tag itself. `streams.py` differs from the prototype's in this one line.
- `test_streams.py` is that commit's with more in it: a CRLF split between two reads inside one event, and the cap on a line that never ends (`3316c3de`); what the first tag settled, in later pieces (`13eef08e`); and the answer cut after the opening tag (`db0656ef`).
- The README, `overview.md` and `repository.md` say what the package holds now; the prototype's commit changed no docs.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/streams.py` | new: the line, event and JSON-line readers and the thinking splitter |
| `core/models/tests/test_streams.py` | new: their tests |
| `core/models/README.md` | how an answer is read |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package holds the answer readers too |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code: `test_streams.py` failed with no module `fource.models.streams`, then with no name `ndjson_objects`, then with no name `ThinkSplitter`. The test for the lone opening tag failed in all four of its cases before the fix. `uv run pytest core/models` now gives 68 passed, 49 before this branch.

Broken on purpose, each then restored: the first round showed that the prototype's tests could not fail on the split CRLF or on the cap for a line that never ends; with `3316c3de`, each of eight deliberate breaks of `streams.py` made one test fail.

A review before pushing compared the branch with the prototype and found three things, all fixed:

- Two guards of the late-close rule could each be removed with every test passing; `13eef08e` adds the test, and each removal now fails it.
- The README said a line holding NaN or Infinity is unreadable, although only the literals are refused (`98d6c241`).
- The lone opening tag above.

Then, at `236f4b87`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 327 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 144 files scanned, 5 bundled services checked.
- `test`: 1081 passed, 111 deselected in 182 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 1.8 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the three earlier gateway branches and this one, at `236f4b87`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `236f4b87` changes only docs: this entry and the log index. No test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: the readers serve its points 5 (thinking apart from the answer), 8 (keep-alive lines are not progress), 9 (an answer that can't be read is `model_failed`) and 10 (it caps what it reads).

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing reads a server's answer yet: the server link and the adapters come on the next branches.
- A number too large for a float, such as `1e400`, is read as infinity rather than refused; the embeddings branch is to check that vectors are finite.
- In an answer passed on as it comes, a block the template opened stays in the text; `late_close` only says so.
- ADR-0045 waits on R1.
