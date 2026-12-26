---
title: "Model gateway: the server's kind, its model list and health's question"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-gateway
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: the server's kind, its model list and health's question

## What changed

[`core/models`](../../../../core/models/README.md) gains the first part of its gateway, `gateway.py`, and two public names, `Gateway` and `open_gateway`.

- **One server:** `open_gateway` builds the gateway from the model server's settings: the URL, key, kind, time limit and concurrency cap. Without a URL it is off. Building it sends nothing.
- **The kind** is the one the settings give, or with `auto` what the search finds the first time it is needed, one search at a time. A kind the search says to keep is kept; otherwise the next call searches again.
- **`models()`** gives the server's models as it reports them, asked for afresh and within the time limit. It calls no model and records nothing.
- **`ping()`** is health's question: one GET of one model list with the key, within 3 s. It never searches, waits for a load or tries again.

Nothing in 4CE builds a gateway yet, and the gateway sends no chat or embedding: no call returns a result.

## Why

WP-MD-01, the model gateway, eleventh branch, stacked on [`wp/WP-MD-01-ollama`](2026-12-26-wp-wp-md-01-ollama.md). The rest of 4CE is to reach a model server through one object, which holds the server's kind and its settings, before health, the calls and the model list build on it.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commits `9c2b0f9`, `4afea44` and `fdfe3ee`. `gateway.py` is the prototype's apart from its docstrings, which cite ADR-0045 and say only what this branch does. The one fix the plan lists for this part: the stand-in for storage wiring in `fdfe3ee`, `core/storage`'s `standin.py` and its export, is left out, since the storage wiring it stood in for is real here. No behaviour of the gateway differs from the prototype. Changed while porting:

- The tests of the search and the list, of building from the settings and of `ping()` are commits of their own, each before its code.
- Cases for one search when calls start together, for `models()` giving up at the time limit and for that limit coming from the settings (`b7debc31`, `1f7687ed`).
- The `ping()` test allows under 1 s instead of under 5 s, so a limit of 3 s written into `ping()` in place of `PING_SECONDS` fails it (`39503178`).
- The README has a section for the gateway, and `core/common/README.md`, `overview.md` and `repository.md` say what is built now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/gateway.py` | new: the gateway's kind, model list, health question and building from the settings |
| `core/models/src/fource/models/__init__.py` | exports `Gateway` and `open_gateway` |
| `core/models/tests/test_gateway.py` | new: their tests |
| `core/models/README.md` | what the gateway does and does not do yet |
| `core/common/README.md` | only the gateway reads the model settings, and nothing builds one yet |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package has the kind search, the model list and the health question |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of each part were committed before its code and failed first: with no `Gateway` to import, then no `open_gateway`, then 7 failures for `ping()`. The cases of `b7debc31` came after the code and pin what it already did. `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 227 passed, 210 before this branch; the 17 new ones are `test_gateway.py`'s.

The code was broken on purpose, one rule at a time, each then restored: no lock on the search, no time limit in `models()`, `ping()` waiting for a load, `ping()` ignoring the Ollama kind and `ping()` not reading the body. Each of those failed a test.

A review before pushing compared the branch with the prototype, file by file, and broke the search lock again, which failed the case for calls that start together. It found two small things, both changed: the `ping()` test's bound (`39503178`) and the README saying a found kind is kept until the gateway is closed, when closing only closes the client (`a6f41d6c`). The body of `39503178` says only the patched limit can pass under 1 s; a limit under 1 s written into `ping()` would pass too, and the commit is left as it is.

Then, at `a6f41d6c`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 347 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 157 files scanned, 5 bundled services checked.
- `test`: 1240 passed, 111 deselected in 178 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the ten earlier gateway branches and this one, at `a6f41d6c`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `a6f41d6c` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves part of its point 2 (one gateway, `models()` and `ping()`), point 3 (the kind set or found, and the adapter it picks) and point 8 (the time limit, for the list). Health itself, its point 11, is not built yet; `ping()` is the question it is to ask.

## Docs updated

`core/models/README.md`, `core/common/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing in 4CE builds a gateway: health and a command come on a later branch.
- The list is kept for a minute and the concurrency cap is made, but only the calls are to use them, and they are not built. No test covers either yet.
- The branch is over the 400 changed lines AGENTS.md gives a pull request.
- ADR-0045 waits on R1.
