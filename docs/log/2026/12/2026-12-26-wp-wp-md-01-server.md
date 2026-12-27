---
title: "Model gateway: the server's health check and models command"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-server
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [apps/server, core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: the server's health check and models command

## What changed

The server now builds [`core/models`](../../../../core/models/README.md)' gateway, the first thing in 4CE to do so.

- **`GET /api/health`** has a new field, `models`: `ok`, `unavailable`, or `off` when `FOURCE_MODEL_SERVER_URL` is unset. It comes from one GET of a model list, and a model server that is down never turns the answer into a 503.
- **`fource-server models`** (`just models`) prints the server's kind and one line for each model it serves: its id, its context, and what the server says it can do. It exits 1 when no model server is configured, or with the gateway's message, which never holds the URL or the key, when the list can't be had.
- **Shutdown** closes the gateway with the live store, the file store and the database engine, each even when one closed before it fails.
- **A new page,** [model gateway](../../../architecture/models.md): the settings, how the server's kind is found, how to start each supported server, what differs between them, the calls, the evidence, the errors, the limits and what no one has verified yet.

Nothing in 4CE calls a model yet.

## Why

WP-MD-01, the model gateway, sixteenth branch, stacked on [`wp/WP-MD-01-embeddings`](2026-12-26-wp-wp-md-01-embeddings.md). Whoever sets 4CE up needs to see that it reaches their model server, and what it serves, before anything depends on it.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `c3d27d0`. Changed while porting:

- The tests are committed before the code.
- The health check's docstring cites ADR-0044 for file storage and ADR-0045 for the gateway, the numbers this repository gave them.
- The prototype's commit `061dfa5`, a stand-in for the file store's wiring, is not taken: the real wiring is kept.
- The health test of an unusable file store, which the prototype does not have, expects `"models": "off"` like the other health tests.
- The test of `models` with no model server also requires Bionic's URL in the message.
- A new test: the gateway is closed even when the live store fails to close.

The new page is based on the text the task plan drafted for it, corrected against the code. Its last section differs from that draft, because this branch has no tests that call a real model server.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/main.py`, `deps.py` | the app builds the gateway, hands it to routes and closes it |
| `apps/server/src/fource/server/routes/health.py` | the `models` field |
| `apps/server/src/fource/server/cli.py`, `justfile` | the `models` command and its recipe |
| `apps/server/tests/test_api.py`, `test_cli.py` | health, shutdown and the command |
| `docs/architecture/models.md` | new: the model gateway's page |
| `docs/architecture/api.md` | health's field, the command, the settings and the five `model_*` codes |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | what the server does with the gateway, and `just models` |
| `docs/README.md`, `docs/architecture/README.md` | the new page's rows |
| `core/models/README.md`, `core/common/README.md`, `apps/server/README.md` | the server builds a gateway; the recipe and health's field |
| `docs/state.md` | what can be done from outside now |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code. With `apps/server/src` put back to what it was before the code, the branch's server tests give 12 failed, 262 passed; with it, `apps/server` (without the PostgreSQL, Redis, MinIO and model-server markers) gives 274 passed, 58 deselected, seven of them new. The line asking for Bionic's URL was added after the code, and failed with the URL taken out of the message.

The code was broken on purpose, then restored: with the gateway not closed on shutdown, and with an unavailable model server counted against health, the shutdown test and health's case for a model server that is down failed.

A review before pushing compared the code and tests with the prototype and checked the new page against the code. It found two small things in the docs, both changed: the pages said `models` always prints the server's kind, when an empty list can leave it unknown (`43d3b05d`), and a sentence of the map read as if the health check and the command used the `model.call` entry (`b81fe3a8`).

Then, at `b81fe3a8`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 355 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 159 files scanned, 5 bundled services checked.
- `test`: 1323 passed, 111 deselected in 207 s. The deselected ones include the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: the first run had 100 passed and 1 failed. `icons.spec.ts` on `/ui` (desktop) timed out after 30 s in `waitForLoadState('networkidle')`; this branch changes nothing in `apps/web/`. The step run again gave 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `pytest -m postgres`, what `just test-postgres` runs: 58 passed, 1376 deselected in 43 s against a local PostgreSQL 18.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the fifteen earlier gateway branches and this one, at `b81fe3a8`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `b81fe3a8` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves its point 11 (health) and, of point 2, the one gateway and its `models()` and `ping()` as the server uses them.
- None new.

## Docs updated

`docs/architecture/models.md` (new), `docs/architecture/api.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/README.md`, `docs/architecture/README.md`, `core/models/README.md`, `core/common/README.md`, `apps/server/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing calls a model yet, so no API client can get one of the five `model_*` codes.
- `fource-server models` prints model ids as the server lists them, with any control characters in them, as the prototype does.
- The command was not tried by hand against Bionic or any other running server.
- llama.cpp's server and Ollama have been run by hand only against the gateway as it was before the port; vLLM, LM Studio and Bionic have not been run.
- `icons.spec.ts`'s `/ui` test can time out while it waits for the network to go quiet (above).
- ADR-0045 waits on R1.
