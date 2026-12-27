---
title: "apps/web: the base models from the server"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-UI-09-models-on-server
pr: null
work_package: WP-UI-09
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: the base models from the server

## What changed

- **A dev build offers the model server's chat models** ([WP-UI-09, part 6](../../../architecture/frontend.md#wp-ui-09-part-6-the-base-models-from-the-server)): `listBaseModels` asks [`GET /api/models`](../../../architecture/api.md#the-model-list) and names each model by its id. With no model server, or one that can't be used, the list is empty. It is read by the model editor, Admin, Models, the task and arena model settings, the automation editor, the playground, the leaderboard with the counts on Admin, Evaluations, and the usage page.
- **No screen waits for the list,** which can take minutes while a model server loads. The new-model page opens without it and its picker says "Loading…". The leaderboard shows its rated models by their ids until the names arrive. The Evaluations counts and Admin, Models' stored settings load on their own.
- **A list the server refuses shows the server's message** as an error toast and counts as empty, so the rest of the screen still loads.
- **A new automation starts on a listed model** where the stand-in's default isn't one of them. A saved automation keeps its model.
- **A demo build doesn't change.**

## Why

The owner's decision of 2026-12-26: a real model list for the web, read by signed-in, approved accounts, holding the model server's kind and models and never its address or key, used by a dev build, with the demo staying as it is. The route is the model gateway's ([log](2026-12-26-wp-wp-md-01-model-list.md)); this branch connects the screens to it. The backend stream built it at the owner's direction, for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`server.ts`, `server.test.ts`, `source.ts`, `source.test.ts`, `index.ts`) | the list from the server |
| `apps/web/src/lib/ui/base-models.ts` | the one way a screen takes the list: a refusal shown, then an empty list |
| `apps/web/src/lib/ui/components/` (`ModelEditor`, `AdminModels`, `AdminSettings`, `AutomationEditor`, `PlaygroundChat`, `Leaderboard`, `SettingsUsage` and view tests) | the screens |
| `apps/web/src/routes/workspace/[tab]/create/`, `apps/web/src/routes/admin/evaluations/` | the new-model page and the counts, and their tests |
| `apps/web/e2e/` (`server.ts`, `models.spec.ts`), `apps/web/playwright.config.ts` | the browser test against a real server with a stand-in model server |
| `apps/web/README.md` | what comes from the server |
| `docs/architecture/` (`frontend`, `web-data-contract`, `web-screens`, `design-system`, `api`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, with `wp/WP-MD-01-model-list` at `bf317c75` merged into `wp/WP-UI-06-session-end` at `08c5bfae` (`9f0007a8`). The merge's conflicts were in indexes and `api.md`, and both sides were kept.

Tests before the code they test:

- `server.test.ts` and `source.test.ts`: 4 failed.
- The automation's fallback, the new-model page's load (by its time limit) and the picker's loading state each failed before their code.
- `model-list-refused.test.ts`: 6 of 6 failed, with unhandled rejections.
- The waiting tests for the leaderboard and the evaluations counts: 3 failed.
- `e2e/models.spec.ts` and `create-page.test.ts` came after the code and are covered by the break checks.

Break checks, each restored afterwards:

- Without `serverModels()` in `source.ts`, `e2e/models.spec.ts` fails, showing the stand-in's names.
- Without the check that the automation is new, the saved-automation test fails.
- With Admin, Models loading its settings after the list again, 1 test failed.
- Without the refusal's toast, 1 of the 2 create-page tests failed; with the list never asked for, both did.

Then, at `4bde18ba`, the recipes of `just check`, the web ones as below:

- `lint`: 373 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 1350 passed, 121 deselected; the deselected ones need PostgreSQL, Redis, MinIO or a model server.
- `web-e2e`: 120 passed in 2.1 min (54 desktop, 54 tablet, 9 server, 3 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1599 files, 0 errors, 0 warnings; Vitest 127 files, 848 tests passed; the web tools' tests 3 files, 21 passed.

The PostgreSQL tests (`pytest -m postgres`, against PostgreSQL 18.6), since the branch merges server code. One test failed on some runs, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, each time with `['done', 'queued'] == ['done']`:

- At `4bde18ba`, on 2026-12-26: 58 passed, 1 failed (that test). Run again: 59 passed.
- At `0ffa119f`, which differs from `4bde18ba` only in docs, on 2026-12-27: 58 passed, 1 failed (that test).
- That test alone ten times, at `0ffa119f`: 8 passed, 2 failed.

The failure is not from this branch: the test (on `4ce-core` since 2026-10-31), `core/jobs` and `core/db` are the same as at `08c5bfae`. The test expects the two workers' passes to overlap. In a throwaway test that started the second worker after the first had finished, the second queued the next hour's occurrence, due one hour after the first finished, which is the state the failure shows. Its fix is pushed on `fix/WP-F-07-recurring-occurrence-race` at `3631f194`: each worker's insert waits until the other has looked too, with the test's assertions unchanged. This branch doesn't hold that fix, and it was not run here.

The docs check ran with `--base 9f0007a8`, the merge commit, so that only this branch's own entry counts, not the merged branches'. No real model server was run for this branch. The commits after `4bde18ba` change only docs: `docs/state.md`, this entry and its index row.

## Decisions

- No new ADR. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 4 (a screen shows a refusal) and point 5 (`server.ts` writes its shapes by hand, so this doesn't wait for the generated client, WP-UI-05, part 2).
- **The browser tests' stand-in model server has LM Studio's shape,** not a generic OpenAI-compatible one, because a generic server doesn't mark its embedding models and the test has to show one left out.
- **The new-model page asks for the list after it opens,** not in its load, so a slow model server doesn't hold the page back.
- **Every screen takes the list through `baseModelsFrom`,** so a refusal is handled in one place and shown once.
- **Reviewed before pushing.** The review found two gaps and one smaller one, all closed: six screens neither caught nor showed a refused list (`1dca3991`), the leaderboard and the evaluations counts still waited for it (`33780524`), and nothing rendered the new-model page (`3938325b`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-6-the-base-models-from-the-server) (part 6), the [web data contract](../../../architecture/web-data-contract.md) (`listBaseModels`), [web screens](../../../architecture/web-screens.md) (base models in a dev build), the [design system](../../../architecture/design-system.md) (loading and refusals), [the API](../../../architecture/api.md) (connecting the web app), `apps/web/README.md`, [state](../../../state.md) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- **For the frontend owner:** the playground's answers, the access preview's models, the workspace's own models, the check that a new model's ID is free, and the usage and leaderboard figures are still stand-in data, beside the server's model names.
- A server that doesn't mark its embedding models (llama.cpp's server, vLLM, a generic one) has them listed with the chat models ([model gateway](../../../architecture/models.md)).
- Apart from the new-model page's picker and the leaderboard, a screen's model choices are empty until the list arrives, with nothing saying it is loading.
- The recurring-job test above fails on some runs until `fix/WP-F-07-recurring-occurrence-race` (`3631f194`) is merged.
- With no pull request, CI (Linux and macOS) has not run this.
