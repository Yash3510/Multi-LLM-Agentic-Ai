---
title: "Accounts, part 1: sign-up with approval"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-24
branch: wp/WP-ID-02-signup
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/common, core/identity, core/ledger, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: sign-up with approval

## What changed

- **`FOURCE_SIGNUP`** (`core/common`'s `Settings`): `approval`, the default, where anyone may ask for an account and an Admin approves it, or `off`. Any other value fails at start-up.
- **`sign_up(session, email=, password=, display_name=, secret=, ttl=, address=, allowed=)`** (`core/identity`, new module `accounts`) makes an account with no role, which waits for an Admin to approve it, and signs its owner in with `start_session` ([identity](../../../architecture/identity.md#signing-up)). Its `identity.user.create` entry names the new user, with `via` `signup` and no roles. `allowed` says whether the server takes sign-ups; the caller decides it.
- **Refusals, in this order:** sign-up off, `signup_closed` (403); setup still open, `setup_needed` (409), so sign-up never makes the first account; the email taken, `email_taken` (409), also when two sign-ups with one email race past the check. Each writes `identity.signup.refused` (actor `anonymous`, the reason, the account when the email has one, and the client address only as its keyed hash), committed before the error is raised. A weak password or an invalid email records nothing.
- **`user_by_email(session, email)`:** the user with an email, matched as sign-in matches it; a refused sign-up uses it to name the account.
- **Ledger:** the entry type `identity.signup.refused`.

## Why

WP-ID-02, part 1 (ADR-0048, point 5). People ask for an account themselves, and an Admin decides who gets in and with which roles. The endpoint that calls `sign_up` comes in the next branch.

## Files

| Path | Change |
| --- | --- |
| `core/common/src/fource/common/settings.py` | `signup` |
| `core/identity/src/fource/identity/accounts.py`, `errors.py`, `service.py`, `__init__.py` | new: `sign_up`; `SignupClosed`, `SetupNeeded`, `user_by_email` |
| `core/ledger/src/fource/ledger/chain.py` | `EntryType.SIGNUP_REFUSED` |
| `core/common/tests/test_settings.py`, `core/identity/tests/test_accounts.py` (new) | the setting; sign-up, its three refusals and two sign-ups at once |
| `apps/server/tests/test_postgres.py`, `.env.example` | after the review: a sign-up racing another insert of its email on PostgreSQL; `FOURCE_SIGNUP` in the example settings |
| `docs/architecture/` (`identity`, `ledger`, `api`), `core/identity/README.md`, `core/common/README.md`, `docs/adr/0048-managing-accounts.md` and its row in `docs/adr/README.md`, `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was seen failing before the code that makes it pass, run with `.venv\Scripts\python.exe -m pytest <files> -q -p no:cacheprovider -m "not postgres and not redis and not minio"` (the selection `just test` makes) at each commit as pushed:

- `FOURCE_SIGNUP`: `core/common/tests/test_settings.py` at `16cde524`: `AttributeError`, 1 failed, 51 passed; at `b8589a9f`, with the setting, 52 passed.
- Sign-up makes a waiting account, and a taken email is recorded: `core/identity/tests/test_accounts.py` stopped at a collection error at `de519a11`, since `sign_up` doesn't exist yet.
- Sign-up switched off, before setup, and two at once: the same file stopped at a collection error at `1dcc3fc8`, as `sign_up`, `SignupClosed` and `SetupNeeded` don't exist yet. At `97efb2e4`, with `sign_up`, `core/identity` 100 passed.
- Three tests came after the review, and after the code: an email no database can store is still refused and recorded (`b127a3ce`); sign-up switched off before setup says it is closed, and an invalid sign-up makes and records nothing (`767fab55`). Each passes, so `sign_up` was then broken at run time from a script kept outside the repo, and `core/identity/tests/test_accounts.py` caught every break: `user_by_email` without its guard against text no database stores failed the first (its surrogate case), the two refusals swapped failed the switched-off one, and invalid input recorded failed the invalid sign-up's three cases.
- A sign-up racing another insert of its email on PostgreSQL (`17b2d60f`) came after the review too: the other insert stays uncommitted until the sign-up's own insert waits on it, since two sign-ups started together didn't overlap there (the second waited for a new connection until the first had committed). With `create_user` re-raising the database's error on an email clash instead of answering `email_taken`, from a pytest plugin kept outside the repo, it failed (`assert 'IntegrityError' == 'EmailTaken'`); unbroken, it passes.

Then `just check` at `31dd6b3d`, one recipe at a time, on Windows 11:

- `lint`: 286 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass. `just docs` runs without `--base`, so it skipped the rules for a branch (one work-log entry, drift, ADRs). Run after the review, `.venv\Scripts\python.exe tools/docs_check.py --base eb138fc7` failed at `81dd8747`, the entry as first pushed (`docs/adr/README.md: covers docs/adr/ which changed; update the page`), which `286930f9` put right; it passes at this branch's tip.
- `test`: 863 passed, 100 deselected in 157 s; the deselected ones are the 47 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs: 47 passed in 39 s against a local PostgreSQL 18.6, the version CI uses; after the review, with the new test, 48 passed in 54 s. On Windows psycopg's async mode needs asyncio's selector event loop, so they ran with a local plugin that sets it; on Linux, where CI runs them, it is the default. A first run on an earlier build of this branch, alongside another branch's full check, failed one job-queue test (`test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`: a second occurrence was queued); run alone, it passed six times out of six, and this branch touches no job code. The Redis and MinIO tests have not run here; this branch touches neither.
- `web-e2e`: it couldn't start at `31dd6b3d`, as this worktree had no link to the web app's modules and Playwright wasn't found. With the link, at `abb79b68`, which changes only `api.md`: 101 passed in 1.9 min: 49 desktop, 49 tablet, and the `server` project's 3 against this branch's server.
- `web-lint`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files. `web-test`: 742 passed in 119 files, and the tools' 21 in 3. These two ran once for this stack, in the main checkout at `0d542b27`, an earlier build of it: this branch changes nothing outside `core/` and `docs/`, so `apps/web/` and `tools/` are the same there byte for byte.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 5 in `core/identity` and defines the second of the proposed entry types (point 13), `identity.signup.refused`.
- Sign-up is on by default, as the accounts design has it (the project lead, approved 2026-11-22); the owner confirmed it on 2026-12-23. The owner also asked that an Admin can turn sign-up off from the app. `FOURCE_SIGNUP` stays the server's own setting, and `allowed` is where an Admin's choice will join it: sign-up will need both, so the server's `off` always wins. ADR-0048's point 5 records the owner's word: the default on 2026-12-23, and on 2026-12-25 that rule and the switch's place, a settings table per organisation.

## Docs updated

`docs/architecture/identity.md` (signing up, the two ledger rows), `ledger.md` (the new type and its keyed hash), `api.md` (`signup_closed` and `setup_needed` in the error table, and `FOURCE_SIGNUP` among the settings), `core/identity/README.md` (`sign_up`), `core/common/README.md` (`FOURCE_SIGNUP`), `docs/adr/0048-managing-accounts.md` (point 5, the owner's word on sign-up), `docs/adr/README.md` (ADR-0048 amended), `docs/state.md`, `docs/log/README.md` (this entry's row), and after the review `.env.example` (`FOURCE_SIGNUP`).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing reaches `sign_up` over HTTP yet: `POST /api/auth/signup` comes in the next branch, and `GET /api/setup`, which tells the web app whether to offer sign-up, after it.
- Sign-up reveals that an email has an account (`email_taken`), as a lockout already does; the endpoint, in the next branch, counts sign-ups against the per-address limit, which bounds how fast anyone can probe.
- Nothing checks that the email is the person's: an Admin confirms out of band who asked before approving.
- Waiting accounts have no cap: each is a row, two permanent ledger entries (its creation and its first sign-in) and an argon2 hash.
- An Admin can't turn sign-up off from the app yet. That switch needs the Admin guard and the admin routes of later branches, so it comes as its own branch, `wp/WP-ID-02-signup-switch`, after the role changes.
- One job-queue test on PostgreSQL, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, failed once under load (above): when one worker starts late, its step that keeps a recurring job queued can queue the next interval's occurrence after the other worker has finished this one, which the test doesn't allow for. The review traced it to the test's timing, not the queue; it needs a fix of its own, outside this stack.
