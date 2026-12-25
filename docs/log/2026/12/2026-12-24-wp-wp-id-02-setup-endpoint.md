---
title: "Accounts, part 1: the setup endpoint"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-24
branch: wp/WP-ID-02-setup-endpoint
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the setup endpoint

## What changed

- **`GET /api/setup`** (`apps/server`) answers `{"first_account", "sign_up"}`: whether the organisation still has no account at all (`setup_open`), and whether to offer sign-up, which is when `FOURCE_SIGNUP` is `approval` and the first account exists ([API](../../../architecture/api.md#endpoints)).
- **`POST /api/setup`** takes `{"code", "email", "password", "name"}` and calls `set_up` ([identity](../../../architecture/identity.md#setting-up-a-fresh-server)) with the client address, which a wrong code's ledger entry holds only as its keyed hash. It makes the first account, an Admin, and answers exactly as sign-in does: the same body and the same two cookies.
- **Refusals:** 403 `setup_code_wrong`; 409 `setup_done`, whatever the code, once any account exists; 422 `weak_password`, `invalid_email` and `validation_failed`, which leave setup open and record nothing; 429 `rate_limited`; 503 `rate_limit_unavailable` and `setup_incomplete`. The contract declares 503 for the `GET`, and 403, 409, 422, 429 and 503 for the `POST`.
- **On sign-in's path and budget:** setup runs through `run_sign_in`, so it is counted against the client address together with sign-in and sign-up (key `signin:<address>`) before the code is checked. Over the limit it answers in sign-up's words, "Too many attempts from this address. Try again in a minute.", and when the limit can't be checked, in its own: "Setup is paused: the server can't check its rate limit. Try again in a minute." The approved design gave sign-in, setup and sign-up one wording, where [ADR-0048](../../../adr/0048-managing-accounts.md) point 10 had proposed that sign-in keep its own; on 2026-12-25 the owner chose the one wording, which branch 5 now gives sign-in.
- **Two helpers for a database that isn't set up:** `migrated()` turns a missing table or column into 503 `setup_incomplete` and lets any other database error through as a 500, and `organisation()` answers 503 `setup_incomplete` when the organisation's row is missing. Sign-in, sign-up and both setup calls use them. `signed_in` in `deps.py`, which the session, sign-out and every signed-in route go through, keeps its own copy of the check, with the message written out again.

## Why

WP-ID-02, part 1 (ADR-0048, point 3): the endpoints for the first-run setup that `wp/WP-ID-02-setup` added to `core/identity`, so that a fresh server can make its first Admin from the web app and not only with `fource-server create-user`. `GET /api/setup` is also what tells the web app whether to show the setup form or the sign-up link.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/routes/first_run.py` | new: `GET` and `POST /api/setup`, `SetupState`, `SetupRequest`, setup's two refusal messages |
| `apps/server/src/fource/server/routes/auth.py` | `migrated` and `organisation`; its comments name setup with sign-in and sign-up |
| `apps/server/src/fource/server/main.py` | mounts the setup routes |
| `apps/server/tests/test_first_run.py` | new: setup's answers and refusals, the shared budget, an unmigrated database, a limit that can't be checked |
| `apps/server/tests/test_api.py` | the contract lists both setup routes |
| `docs/architecture/` (`api`, `identity`, `live`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

The setup tests and the contract test were seen failing before the routes existed, apart from the two 422 tests, added after the routes, which passed when added and were then seen failing with a deliberate break (below). Each run used `.venv\Scripts\python.exe -m pytest apps/server/tests/test_first_run.py apps/server/tests/test_api.py -q -p no:cacheprovider -m "not postgres and not redis and not minio"` (the selection `just test` makes) at each commit as pushed:

- Setup makes the first admin, says why it refused, and is closed once an account exists: at `96b314c0`, 5 failed, 80 passed: the four setup cases (the first runs once for each `FOURCE_SIGNUP` value) and the contract test, which now lists both routes.
- The shared budget, an unmigrated database and a limit that can't be checked: at `6b4c96b1`, 8 failed, 80 passed: the same five and these three.
- The refactor alone, at `e12f85ff`: 8 failed, 80 passed, the same eight failing, so sign-in and sign-up answer as before.
- With the routes, at `0e8e0d50`: 88 passed.
- A weak password or an invalid email leaves setup open: at `395d9e1b`, 90 passed. They passed when added, since the route already meets them, so they were then seen failing (both) with the request model briefly made to check the password's length and the email's shape itself, which turns both answers into `validation_failed`.
- `migrated()` was broken at run time, no file changed, and each break was caught: converting every database error fails the test that another database error stays a 500; converting only a missing table fails the test of a database migrated only to `0007`; converting nothing fails the four tests of databases that aren't set up.

Then `just check` at `ebf3ec31`, one recipe at a time, on Windows 11:

- `lint`: 290 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 881 passed, 100 deselected in 170 s; the deselected ones are the 47 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs: 47 passed in 36 s against a local PostgreSQL 18.6, the version CI uses, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows. Two setups at once are tested there at the identity layer (`test_two_setups_at_once_make_one_admin_on_postgres`, from `wp/WP-ID-02-setup`); the setup routes have no PostgreSQL test of their own. The Redis and MinIO tests have not run here: the rate limit's Redis store is unchanged, and `test_first_run.py` checks the endpoints against the in-memory one.
- `web-e2e`: 101 passed in 2.1 min: 49 desktop, 49 tablet, and the `server` project's 3 against this branch's server.
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files; 742 passed in 119 files, and the tools' 21 in 3. This branch changes nothing in `apps/web/` or `tools/`.

After the review (2026-12-25), the setup tests check three things they missed (`795595ac`): the name sent arrives as the account's display name, a wrong code's entry holds the keyed hash of the client address, and both setup calls answer 503 `setup_incomplete` when `FOURCE_ORG` has no row. Each was seen failing with the route broken at run time, from a pytest plugin kept outside the repo: the name dropped (2 failed: the first setup, once for each `FOURCE_SIGNUP` value), the client address replaced by a fixed one (1: the wrong code's), and the state call reading the organisation without checking that its row exists (1: the new test). Unbroken, before and after, the 91 tests in `test_first_run.py` and `test_api.py` passed.

`just docs` runs without `--base`, so it skips the rules CI applies to a branch (one work-log entry, drift and ADRs), and the run above came before this entry existed. `tools/docs_check.py --base dfbabb5b`, the branch below, passes at `fa839d3d`, and with this entry. `just check` at `8c5d0289`: `lint` (291 files already formatted, ruff clean, pyright 0 errors), `imports` (14 contracts kept), `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass; `test` gives 882 passed, 100 deselected in 207 s, one more than before, the new test; `web-e2e` gives 101 passed in 2.3 min (49 desktop, 49 tablet, 3 server). The PostgreSQL, Redis and MinIO tests were not run again, since the fix changes nothing they cover.

The docstring of `Refusals` (`routes/auth.py`), which still said that sign-in keeps its words, now gives all three forms one wording over the limit (`bea8f66d`). `just check` at `bea8f66d`, one recipe at a time: every step passed (`lint`, `imports`, `repo-check`, `neutrality`, `docs`, `licences`, `secrets`, `test` and `web-e2e`); `test` gives 882 passed, 100 deselected (the PostgreSQL, Redis and MinIO tests), and `web-e2e` 101 passed. `web-lint` and `web-test` are as above.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds the endpoints of point 3, and point 10 for setup: one budget per client address with sign-in and sign-up. Over the limit setup shares sign-up's words, and only its 503 is its own; point 10 had proposed that sign-in keep its own words, where the approved design gave all three one wording; on 2026-12-25 the owner chose the one wording, which branch 5 gives sign-in.
- `GET /api/setup` offers sign-up only once the first account exists, since a sign-up before then is refused with `setup_needed`, and never when `FOURCE_SIGNUP` is `off`.

## Docs updated

`docs/architecture/api.md` (both routes, their bodies and refusals, the setup error rows, the shared budget, the envelope the contract declares, `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`, migrating), `identity.md` (setups on the per-address count, the endpoints that call `set_up`, the throttled entry), `live.md` (one count for all three forms; all three fail closed), `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing shows the setup code yet,** so on a real install the setup form can't be used, and the first account still comes from `fource-server create-user`. `fource-server setup-code`, and the code on `serve`'s console, come with the stack's last branch, `wp/WP-ID-02-setup-console-adr`, in the order of the November build this stack ports. Until then, a wrong code's 403 tells the person to copy the code again from the server's console, which doesn't show it yet.
- The web app doesn't call the setup endpoints yet; `apps/web` is the web stream's. Its `createFirstAccount(name, email, password)` takes no setup code: the first-run form needs a code field and should post `{"code", "email", "password", "name"}`. `setupStatus()` should read `first_account`, and `sign_up` to decide whether to show the sign-up link.
- An Admin can't turn sign-up off from the app yet, so `sign_up` follows `FOURCE_SIGNUP` alone: `wp/WP-ID-02-signup-switch`, after the people list.
