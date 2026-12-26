---
title: "Model gateway: the model server's settings"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-settings
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/common, docs]
tags: [4ce, log, models]
---

# Model gateway: the model server's settings

## What changed

- **Five settings** in `core/common`: `FOURCE_MODEL_SERVER_URL` (unset: no model server), `FOURCE_MODEL_SERVER_API_KEY`, `FOURCE_MODEL_TIMEOUT_SECONDS` (300, from 1 to 3600), `FOURCE_MODEL_SERVER_KIND` (`auto`, `llamacpp`, `ollama`, `vllm`, `lmstudio` or `generic`) and `FOURCE_MODEL_CONCURRENCY` (4, from 1 to 64).
- **Checked at start-up, never echoed:** the URL is plain `http` or `https` with an optional path and no user, query or fragment; the key is 1 to 4096 printable ASCII characters with no space at either end.
- **`.env.example`** shows them, commented out.
- **[ADR-0045](../../../adr/0045-model-gateway.md)** (proposed) records the gateway's design before the code that cites it.

Nothing reads the five settings yet.

## Why

WP-MD-01, the model gateway, first branch: it is stacked on the accounts work, one branch per step of the gateway's task plan. On 2026-12-26 the owner decided to port the November prototype of the gateway rather than rebuild it.

The code comes from that prototype, a scratch repository outside this one: the settings, their checks, their tests and the ADR from its snapshot `dc35089`, and the `.env.example` lines and the README's sentences from its commit `5c0ddd4`. Changed while porting:

- The ADR is numbered 0045, not 0042, which went to the motion language. Its number, title and `updated:` date are the only differences in the page.
- `settings.py` keeps the `signup` setting and `core/common/README.md` its `FOURCE_SIGNUP` sentence, which the prototype's base did not have.
- The README row gained a sentence saying nothing uses these settings yet.

## Files

| Path | Change |
| --- | --- |
| `core/common/src/fource/common/settings.py`, `core/common/README.md` | the five settings and the two checks |
| `core/common/tests/test_settings.py` | defaults, the URL, the key, limits and kinds (19 cases) |
| `.env.example` | the settings, commented out |
| `docs/adr/0045-model-gateway.md`, `docs/adr/README.md` | the decision record |
| `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code. Then `uv run pytest core/common/tests/test_settings.py -q -k model` gave 19 failed, 52 deselected: 2 because the settings did not exist and 17 because nothing was refused. With the code, `core/common` gave 79 passed.

Broken on purpose, each then restored: with the URL's path refused, the key's check for spaces at its ends removed, its check for printable characters removed, or the upper bound on concurrency removed, one of the 19 tests failed each time; so did one with the key's ASCII check removed.

A review before pushing compared the branch with the prototype and found three things. Two are fixed: the state page's count and list of proposed ADRs left out 0045 (`3d70636d`), and the README row read as if a model server could already be used (`cd67b60d`). The third is listed under known limits.

Then, at `cd67b60d`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 313 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 1013 passed, 111 deselected in 261 s. The deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: the first run had 100 passed and 1 failed. `icons.spec.ts` on `/ui` (desktop) timed out after 30 s in `waitForLoadState('networkidle')`. This branch changes nothing in `apps/web/`. The rerun gave 101 passed in 2.3 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches and this one, at `cd67b60d`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `cd67b60d` changes only docs: this entry and the log index.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: the settings serve its points 3 (server kinds), 8 (time limit and concurrency) and 10 (the URL and the key stay out of errors).

## Docs updated

`core/common/README.md` (the `Settings` row), `docs/adr/0045-model-gateway.md` (new), `docs/adr/README.md` (its row), `docs/state.md` (the gateway under "In progress"; 23 proposed ADRs), `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- `.env.example` points to `docs/architecture/models.md`, which does not exist yet. It arrives with `wp/WP-MD-01-server`, the branch that wires the gateway into the server.
- ADR-0045 waits on R1.
- The [entry of 2026-12-08](2026-12-08-fix-adr-0047-gitleaks-exception.md) says another branch holds ADR-0045 (company sign-in). No branch in the repository has such a record today, so this one takes the number; that work would need another.
- `icons.spec.ts`'s `/ui` test can time out while it waits for the network to go quiet (above).
