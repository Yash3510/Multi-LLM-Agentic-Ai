---
title: "Accounts, part 1: the last sign-in time"
type: log
status: implemented
owner: R1
updated: 2026-12-24
date: 2026-12-23
branch: wp/WP-ID-02-last-signin
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, core/db, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the last sign-in time

## What changed

- **Migration `0008`** adds `users.last_signin_at`, a nullable UTC time; no table, grant or policy changes ([database](../../../architecture/database.md#migrations)). Every successful sign-in sets it in the transaction that writes its `identity.signin.success` entry; a failed one leaves it alone. Nothing is backfilled, so a database upgraded from `0007` starts every user at null.
- **`start_session(session, user, secret=, ttl=)`** is the end of every sign-in, split out so that setup and sign-up, later in this stack, can sign in the person who has just made their account without asking for the password again. It issues the token, sets `last_signin_at` and writes the entry.
- **`create_user(…, actor=, via=)`:** its `identity.user.create` entry names `system` by default, or the new user (`actor=None`) when people make their own account, and keeps `via` as a ref when given. An email that another insert took after the check (two sign-ups at once) is caught by the unique constraint: the session is rolled back and `EmailTaken` raised. Any other failed insert stays the database's error.
- **`column_missing(error)`** (`core/db`) tells a table that lacks a column a later migration adds from other database errors: SQLite's two wordings ("no such column" when reading, "table … has no column named …" when inserting) and PostgreSQL's state 42703.
- **A database not migrated to `0008`:** sign-in answers `setup_incomplete` (503), as for a missing table. A database migrated only to `0003` now meets the missing column too, since sign-in reads the user before it writes the ledger. The session and sign-out calls answer `setup_incomplete` as well: a token issued before the upgrade stays valid after it, and without this change those calls would meet the missing column with a plain 500. Both routes declare the 503 in the OpenAPI document; any other database error stays a 500.

## Why

WP-ID-02, part 1. The accounts design the project lead approved on 2026-11-22, after answering its questions on 2026-11-17 and 2026-11-20, shows each person's last sign-in in the people list and signs a new account in as soon as it is made. This branch is the first of a stack that brings the accounts build made on `vps` in November onto today's trunk, one step a branch, for the owner to merge in order.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/migrations/versions/0008_add_users_last_signin_at.py` | new: the column |
| `core/identity/src/fource/identity/` (`models.py`, `service.py`, `__init__.py`) | `last_signin_at`, `start_session`, `actor` and `via`, the email race |
| `core/db/src/fource/db/` (`database.py`, `__init__.py`) | `column_missing` |
| `apps/server/src/fource/server/routes/auth.py`, `deps.py` | `setup_incomplete` for a missing column, at sign-in and for every signed-in call |
| `core/identity/tests/test_service.py`, `core/db/tests/test_database.py`, `apps/server/tests/` (`test_api.py`, `test_migrate.py`, `test_postgres.py`) | the tests |
| `docs/architecture/` (`identity`, `database`, `api`), `core/identity/README.md`, `core/db/README.md`, `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code it covers, with `.venv\Scripts\python.exe -m pytest <files> -q -p no:cacheprovider -m "not postgres and not redis and not minio"` (the selection `just test` makes) at each commit: the feature tests failed, and the two guards passed, as guards must.

- `column_missing`: `core/db/tests/test_database.py` stopped at a collection error at `dbf70b8d` (the name doesn't exist yet); at `3912648d`, with the code, 24 passed.
- The last sign-in time: `test_only_a_successful_sign_in_is_kept_as_the_last_one` in `core/identity/tests/test_service.py`, `AttributeError`, 1 failed at `f3ca4676`. Migration `0008` and sign-in on a database migrated only to `0007`, in `apps/server/tests/test_migrate.py` and `test_api.py`: 2 failed at `cf467151`, and still the same 2 at `dff99c5d`, after sign-in learns about missing columns, since nothing reads the column yet. At `525cfb8d`, with the model and the migration, `core/identity/tests`, `core/db/tests`, `test_migrate.py` and `test_api.py`: 175 passed.
- Who made a user and how: `test_creating_a_user_records_who_did_it_and_how`, `TypeError`, 1 failed at `e91a71d0`; at `6af86501`, with the code, `test_service.py` 38 passed.
- `start_session`: `test_service.py` stopped at a collection error at `28790475`; at `8120b1a6`, with the code, 39 passed.
- An email taken by an insert after the check: 1 failed at `9fdd41a2`, while a clash that isn't about the email passed, as it must; at `c753f948`, with the fix, `test_service.py` 41 passed.
- A token from before `0008`, and the contract's 503s: 2 failed at `4834fcf0`, while another database error on a signed-in call passed as a 500; at `f62db39c`, with the fix, `apps/server/tests`, `core/identity/tests` and `core/db/tests`: 275 passed and 45 deselected.
- After the second review, PostgreSQL's missing column or table (42703, 42P01) at sign-in and on a signed-in call, four cases in `test_api.py` at `ca25a57f`: they pass on the code as it is, since they pin handlers that already exist. With each handler broken in turn at run time, by a script that swaps one name in its module before running `test_api.py`, they fail: `ProgrammingError` left out of sign-in's handler, 2 failed; out of `signed_in`'s, 2 failed; the missing-table check left out of `signed_in`'s, 1 failed.

Then `just check` at `ca25a57f`, one recipe at a time, on Windows 11:

- `lint`: 279 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 827 passed, 98 deselected in 162 s; the deselected ones are the PostgreSQL, Redis and MinIO tests, run apart.
- `pytest -m postgres`, what `just test-postgres` runs: 45 passed in 39 s against a local PostgreSQL 18.6, the version CI uses, this branch's test of `0008` among them. On Windows psycopg's async mode needs asyncio's selector event loop, so they ran with a local plugin that sets it; on Linux, where CI runs them, it is the default. The Redis and MinIO tests have not run here; this branch touches neither.
- `web-e2e`: the first run had 100 passed and 1 failed: `icons fit their buttons on /ui` (desktop), a page on the web app's own sample data, timed out after 30 s waiting for the page to go quiet while other jobs loaded the machine. Run again alone: 101 passed in 1.9 min: 49 desktop, 49 tablet, and the `server` project's 3 against this branch's server.
- `web-lint`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files. `web-test`: 742 passed in 119 files, and the tools' 21 in 3. Both failed in this branch's own worktree, whose `apps/web/node_modules` is a link into the main checkout: web-test could not load its modules there, and web-lint exited 1. They ran in the main checkout at `0d542b27`, an earlier build of this stack: this branch changes nothing outside `core/`, `apps/server/` and `docs/`, so `apps/web/` and `tools/` are the same there byte for byte.

## Decisions

- Follows the accounts design (the project lead, approved 2026-11-22) and the plan for this part (the owner, 2026-12-22). The decision record for the whole stack, ADR-0048 (proposed), comes with the next branch, `wp/WP-ID-02-setup-code-and-lock`.
- Today's migration file is kept over the November build's batch version: SQLite 3.35 or later adds and drops the column in place, and PostgreSQL's grant and policy on `users` cover it unchanged.
- A signed-in call on a database not migrated far enough answers `setup_incomplete`, not a 500. The November build left that call a 500; the review of `wp/WP-ID-02-people`, the first build of this part on today's trunk, found it.
- **Reviewed before it was pushed, and rebuilt from the review.** Sign-in learns about missing columns before the column arrives, so the existing `0003` sign-in test no longer fails in between. The identity change is four commits, one feature each, each after its failing test. Two tests are new, another database error on a signed-in call stays a 500 and a failed insert that is not about the email stays the database's error, and the contract test now lists the 503 of the session and sign-out calls. The November test of the last sign-in time is left out: `test_only_a_successful_sign_in_is_kept_as_the_last_one` checks all it did and more. `keyed_digest` is shared within the package from the next branch on, with the setup code that uses it.
- **Reviewed again after it was pushed.** No test sent PostgreSQL's form of a missing column or table, a `ProgrammingError` rather than SQLite's `OperationalError`, through sign-in or `signed_in`, so leaving out either handler passed every test; four cases now do. This entry's account of how it was verified was corrected too: the command the runs used, the commits, the browser tests by project, and the web checks that could not run in this branch's worktree.

## Docs updated

`docs/architecture/identity.md` (`last_signin_at`, creating users, `start_session`, the ledger row), `database.md` (`0008`), `api.md` (what `setup_incomplete` means, and the migrate bullet), the READMEs of `core/identity` and `core/db`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- `last_signin_at` stays null for everyone who signed in before `0008` until their next sign-in; that history is in the ledger as `identity.signin.success`.
- "The database isn't set up yet" is written in two places, sign-in and `signed_in`; a later branch of this stack makes it one.
