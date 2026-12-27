---
title: "apps/web: an empty server for the first-run tests"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-UI-06-first-run-e2e
pr: null
work_package: WP-UI-06
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: an empty server for the first-run tests

## What changed

- **The browser tests start a second throwaway server, with no account,** on port 4315, behind its own dev server on 4314. The new `first-run` project runs `e2e/first-run.spec.ts` against it; the desktop and tablet projects leave that file out.
- **`e2e/server.ts` writes the setup code to a file** when `E2E_SETUP_CODE_FILE` is set: it runs `fource-server setup-code` after `migrate` and writes the output to `test-results/setup-code`, without showing it.
- **Both throwaway servers allow one address 600 attempts a minute** (`FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`), because every test comes from the same address.
- **One first test:** the file holds a setup code, and `GET /api/setup`, asked through the dev server, answers `first_account: true`.

## Why

First-run setup, which [WP-UI-06](../../../architecture/web-screens.md#proposed-work-packages)'s next part connects to the server, answers only while the server has no account, and the server the sign-in tests use starts with its accounts. This is test set-up only, with no app code, split from that part to keep it small. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/e2e/` (`server.ts`, `account.ts`, `first-run.spec.ts`), `apps/web/playwright.config.ts` | the empty server, its dev server, the project and its first test |
| `apps/web/README.md`, `docs/architecture/frontend.md` | the second server and its ports |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-06-waiting-page` at `ec10914d`.

Tests first, with `npm --prefix apps/web run e2e -- --project=first-run`:

- Before the change to `server.ts`: 1 failed (no file at `test-results/setup-code`). With it: 1 passed.
- Break checks of `server.ts`, each restored afterwards: writing an empty file failed the test, and so did writing text that is not a setup code.
- With Vite's cache moved aside first, `--project=server --project=first-run`: 5 passed.

Then every recipe of `just check` at `7ad03436`, the web ones as below:

- `lint`: 317 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the branch's history) pass.
- `test`: 1010 passed, 111 deselected; the deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run, as this branch changes no server code.
- `web-e2e`: 113 passed in 2.4 min (54 desktop, 54 tablet, 4 server, 1 first-run). The setup code is not in the run's output.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1585 files, 0 errors, 0 warnings; Vitest 119 files, 746 tests passed; the web tools' tests 3 files, 21 passed.

The commit after `7ad03436` changes only docs: this entry and the log index. At the tip, `tools/docs_check.py --base ec10914d` passes with the rules CI applies to a branch.

## Decisions

- No ADR. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md) connects the screens one at a time; this gives the next one a server to be tested against.
- **The code file is in `test-results`,** which Playwright empties before it starts the servers, so a run never reads an earlier run's code.
- **The test asks through the dev server,** so it also checks that this dev server sends `/api` to the empty server.
- **Reviewed before it was pushed.** The review found nothing important. Two small gaps were closed: the script's header gave a wrong reason for using it only with no accounts (`07fc4f05`), and the test accepted any text as the code (`7ad03436`).

## Docs updated

[Frontend](../../../architecture/frontend.md#the-browser-tests-servers) (the browser tests' servers), the [web app's README](../../../../apps/web/README.md) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- The `first-run` project only checks the set-up so far; setting up the first account in the app comes with WP-UI-06, part 3.
- Playwright starts every server in the config, so any e2e run now starts this one and its dev server too.
- With no pull request, CI (Linux and macOS) has not run this.
