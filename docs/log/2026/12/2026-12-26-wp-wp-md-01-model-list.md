---
title: "Model gateway: the model list for signed-in accounts"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-model-list
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [apps/server, core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: the model list for signed-in accounts

## What changed

A signed-in, approved account can read the configured model server's chat models.

- **`GET /api/models`** answers `{"reachable", "kind", "models": [{"id", "context_length"}]}` to any approved account, whatever its role. Models the server marks as embeddings only are left out. With no model server, or one that can't be reached or used, it answers 200 with `reachable` false and nothing else: never the server's address, its key or its words. A signed-out caller gets `not_authenticated` and a waiting account `approval_pending`, before the model server is asked. It calls no model and writes no ledger entry.
- **`Gateway.models(cached=True)`** gives the list the gateway already holds while that is under a minute old, which the route uses. The `models` command still reads the list each time.

The web app doesn't ask for the list yet.

## Why

WP-MD-01, the model gateway, eighteenth branch, stacked on [`wp/WP-MD-01-live-tests`](2026-12-26-wp-wp-md-01-live-tests.md). On 2026-12-26 the owner decided that the web app's model list should show the real models in a development build, through one read-only route that gives the model server's kind and models and never its address or key. The demo build keeps its stand-in list.

This code is new: the November prototype of the gateway, which the earlier branches were ported from, has no such route. Its `models()` read the list again on every call, so a route that asks it for the held list needed the `cached` keyword.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/routes/models.py` | new: the route |
| `apps/server/src/fource/server/main.py` | the app includes it |
| `apps/server/tests/test_models.py` | new: ten tests of the route |
| `core/models/src/fource/models/gateway.py`, `core/models/tests/test_gateway.py` | `models(cached=True)` and its test |
| `core/models/README.md` | when the list is read and when the held one is given |
| `docs/architecture/api.md` | the route's row and section, and the model codes' note |
| `docs/architecture/models.md` | the route beside health and the `models` command |
| `docs/state.md` | what can be done from outside now |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code. The gateway test failed with a `TypeError`, there being no `cached` argument, and the eight route cases of the time failed, there being no route. With the embedding filter and the cached read then taken out, two tests failed; with them back, the eight passed.

A review before pushing read the branch's changes. It found one claim in the docs that was wrong: the API page said that asking often costs the model server one request a minute. Reading a list takes one or two requests, and a failed read holds nothing, so a server that is down is asked every time (`7597b05e`; the body of `8b394037` makes the same claim and is left as it is). It also found two things no test held, each now tested, and each test was seen to fail with the code broken: a model the server does not mark stays listed (`54e7904e`), and the API's contract declares the route's refusals (`eec4c5ea`). The body of `eec4c5ea` says the web app's types are generated from that contract: the web app writes them by hand today.

Then, at `7597b05e`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 360 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 162 files scanned, 5 bundled services checked.
- `test`: 1334 passed, 120 deselected in 216 s. The deselected ones include the live tests and the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: 101 passed in 1.8 min (49 desktop, 49 tablet, 3 server).
- `pytest -m postgres`, what `just test-postgres` runs: 58 passed, 1396 deselected in 44 s against a local PostgreSQL 18.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the seventeen earlier gateway branches and this one, at `7597b05e`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `7597b05e` adds only this entry and the log index's row. The tests answer from a stand-in transport: no test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: the route serves what its point 2's `models()` lists.
- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: the route takes an approved account (point 6).
- None new.

## Docs updated

`docs/architecture/api.md`, `docs/architecture/models.md`, `core/models/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The web app doesn't use the route yet: a later part of WP-UI-09 does.
- llama.cpp's server, vLLM and a generic server don't say which models only embed, so those are listed with the chat models.
- With no list under a minute old, a server that is down or refuses the key is asked on every request, and the route has no limit of its own on how often an account asks.
- An answer can wait up to `FOURCE_MODEL_TIMEOUT_SECONDS` (300 by default) for a slow or loading server.
- The route has not been tried against a real model server.
- ADR-0045 waits on R1.
