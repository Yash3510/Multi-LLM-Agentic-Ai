---
title: "Model gateway: results and errors"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-results
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: results and errors

## What changed

- **What a call gives back,** in [`core/models`](../../../../core/models/README.md): `ChatResult`, `StreamChunk`, `EmbedResult`, `Usage`, `FinishReason` and `ModelInfo`. The model's thinking is kept apart from its answer, the finish reason is one of `stop`, `length`, `stopped` or `other`, `Usage` says whether the server reported the counts, and `ModelInfo` leaves `None` whatever the server doesn't say. The reprs leave out text, thinking and vectors, and keep model ids.
- **How a call fails:** five kinds of `ModelError`, each with its published code and status, a `Reason` for logs and retries and a fixed message per reason that never quotes the server, the model id, the URL or the key. They are `model_unavailable` (503), `model_timeout` (504), `model_failed` (502), `model_context_exceeded` (413, with the token counts when known) and `model_unsupported` (503).

These are types only: nothing connects to a server or calls a model yet, so nothing returns a result or raises one of these errors.

## Why

WP-MD-01, the model gateway, third branch, stacked on [`wp/WP-MD-01-requests`](2026-12-26-wp-wp-md-01-requests.md). What comes back and what can go wrong are settled before the adapters, so that every server's answers and refusals are mapped onto one set.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `7527246`. `errors.py`, `test_errors.py`, `test_results.py` and the additions to `types.py` are that commit's. Changed while porting:

- `__init__.py` cites ADR-0045, not 0042.
- The README says that the package holds only types; its error row names all five codes, and its rows also name `FinishReason` and `thinking_off`.
- `docs/architecture/overview.md` and `repository.md`, which said the package held only requests, now name the results and errors too.
- The docstring of `types.py` covers results as well as requests (`1ffdff3b`).

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/errors.py` | new: the reasons, their messages and the five errors |
| `core/models/src/fource/models/types.py`, `__init__.py` | the result types and the public names |
| `core/models/README.md` | what a call gives back and how it fails |
| `core/models/tests/` | `test_errors.py` and `test_results.py` |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | what the package holds so far |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code: `test_results.py` failed with `cannot import name 'ChatResult'`, and `test_errors.py` with `cannot import name 'ModelContextExceeded'`. `uv run pytest core/models` gives 49 passed, 47 before this branch.

Broken on purpose, each then restored: thinking, vectors or a stream's text shown in a repr, `model_unsupported` given status 400, two reasons sharing one message, and the context count dropped. Each of the six gave 1 failed, 48 passed.

A review before pushing compared the branch with the prototype and found one small thing, fixed: the docstring of `types.py` still spoke of requests only.

Then, at `1ffdff3b`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 324 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 142 files scanned, 5 bundled services checked.
- `test`: 1062 passed, 111 deselected in 251 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 2.4 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the two earlier gateway branches and this one, at `1ffdff3b`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `1ffdff3b` changes only docs: this entry and the log index. No test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: these types serve its points 2 (the result types), 5 (thinking apart from the answer), 9 (the errors) and 10 (no content in a repr).

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing returns a result or raises an error yet: streams, the server link and the adapters come on the next branches.
- ADR-0045 waits on R1.
