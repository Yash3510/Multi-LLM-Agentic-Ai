---
title: "Accounts, part 1: the setup code and the organisation lock"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-23
branch: wp/WP-ID-02-setup-code-and-lock
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, core/db, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the setup code and the organisation lock

## What changed

- **The setup code** (`core/identity`, new module `first_run`): `setup_code(secret, org_id)` derives the code that setting up a fresh server will ask for, later in this stack. It is the first 80 bits of HMAC-SHA256 over the organisation's id, under a key derived from `FOURCE_SECRET_KEY` for this purpose alone (context `4ce-setup-code-v1`), written as four groups of four characters of Crockford's base32. Every process of an installation derives the same code and nothing is stored. `setup_code_matches(entered, secret, org_id)` forgives spaces, hyphens (-), case and the look-alikes O, I and L, then compares in constant time ([identity](../../../architecture/identity.md#the-setup-code)). `keyed_digest`, which the ledger's keyed hashes already used, is now shared within the package for it.
- **The organisation lock** (`core/db`): `lock_org(session)` waits for, then holds, the session's organisation lock until its transaction ends, so that a check and the write it allows are one step across processes. On PostgreSQL it is `pg_advisory_xact_lock`, keyed by a 64-bit hash of the organisation's id, since the app role can't lock the organisation's row; on SQLite, a write that touches no row, which takes the database's write lock at once, and a call that waits gives up after the driver's busy timeout, 5 seconds by default ([database](../../../architecture/database.md#organisation-sessions)).
- **[ADR-0048](../../../adr/0048-managing-accounts.md), managing accounts** (proposed): one decision record for the whole accounts stack, linked from the identity and database pages.

## Why

WP-ID-02, part 1. Setting up a fresh server from the browser needs a secret that only someone at the server's console can read, and its "no user yet" check must not race the first account being made. The next branch builds setup on both.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/first_run.py`, `__init__.py`, `service.py` | new: the setup code; `keyed_digest` shared within the package |
| `core/db/src/fource/db/database.py`, `__init__.py` | `lock_org` |
| `core/identity/tests/test_first_run.py` | new: the code's form and alphabet, and what typing it forgives |
| `core/db/tests/test_database.py`, `apps/server/tests/test_postgres.py` | the lock on SQLite, and under the app role on PostgreSQL |
| `docs/adr/0048-managing-accounts.md`, a row in `docs/adr/README.md` | new: the accounts record |
| `docs/architecture/` (`identity`, `database`), `core/identity/README.md`, `core/db/README.md`, `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test but the lock's PostgreSQL test was seen failing before the code that makes it pass, run with `.venv\Scripts\python.exe -m pytest <files> -q -p no:cacheprovider -m "not postgres and not redis and not minio"` (the selection `just test` makes) at each commit as pushed:

- The setup code: `core/identity/tests/test_first_run.py` stopped at a collection error at `446028b5`, since `first_run` doesn't exist yet; at `9a1292fe`, with the code, `core/identity/tests` 88 passed.
- The organisation lock: `core/db/tests/test_database.py` stopped at a collection error at `eb762b5d`, since `lock_org` doesn't exist yet; at `221b037f`, with the code, 27 passed.
- The lock's PostgreSQL test comes after the code, as it did in November, so after this branch's review it was broken twice at run time by a pytest plugin kept outside the repo, with `.venv\Scripts\python.exe -m pytest apps/server/tests/test_postgres.py -m postgres -k organisation_lock -p win_selector_loop -p <that plugin> -p no:cacheprovider` against the local PostgreSQL below. With the lock doing nothing (`_ADVISORY_LOCK` a plain `SELECT`) it failed on the order of events (`At index 1 diff: 'same organisation' != 'first ends'`); with one key for every organisation (`_lock_key` returning 1) it timed out waiting for the other organisation (`TimeoutError`). Unbroken, it passes.

Then `just check` at `ce3d74c0`, one recipe at a time, on Windows 11:

- `lint`: 282 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 850 passed, 99 deselected in 143 s; the deselected ones are the PostgreSQL, Redis and MinIO tests, run apart.
- `pytest -m postgres`, what `just test-postgres` runs: 46 passed in 50 s against a local PostgreSQL 18.6, the version CI uses, this branch's test of the organisation lock among them. On Windows psycopg's async mode needs asyncio's selector event loop, so they ran with a local plugin that sets it; on Linux, where CI runs them, it is the default. The Redis and MinIO tests have not run here; this branch touches neither.
- `web-e2e`: 101 passed in 1.8 min: 49 desktop, 49 tablet, and the `server` project's 3 against this branch's server.
- `web-lint`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files. `web-test`: 742 passed in 119 files, and the tools' 21 in 3. These two ran once for this stack, in the main checkout at `0d542b27`, an earlier build of it: this branch changes nothing outside `core/`, `apps/server/` and `docs/`, so `apps/web/` and `tools/` are the same there byte for byte.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, new here: one record for the whole accounts stack. This branch builds the code itself (point 2) and the lock (point 4); their callers come later. It named what in it no one had approved: the token version of point 11, the stack of branches, sign-in keeping its own rate-limit messages (point 10), where the approved design gave the three forms one wording, and three details of the takeover (point 11). On 2026-12-25 the owner approved the token version, now migration `0010`, and the takeover's details, chose the one wording for point 10, and approved keeping the sign-up switch in a settings table per organisation (point 5, migration `0009`); only the stack of branches is still unapproved. It replaces the draft ADR-0048 of 2026-12-22 on `wp/WP-ID-02-people` (`1cc9f52b`), which isn't merged, taking in its points with the token version in place of `users.tokens_valid_after`; the owner decides whether to close that branch.
- Follows the accounts design (the project lead, approved 2026-11-22): how the code is derived and written, and a lock on both engines.
- The November build named the module `setup` and renamed it `first_run` two commits later; here it is `first_run` from the start, because the repository check refuses any file named `setup.py`.
- **Reviewed before it was pushed.** The review found nothing wrong in the code; each of its points is a commit of its own, before this entry: ADR-0048 is linked from the identity and database pages and the two READMEs; the identity page no longer says the setup code has a caller; the ADR dates the design's approval 2026-11-22 and names what is new in it; its point 11 keeps a sign-in that races a takeover from writing the old password back; and the docs say how long the lock waits on SQLite.

## Docs updated

`docs/adr/0048-managing-accounts.md` (new) and a row in `docs/adr/README.md`, `docs/architecture/identity.md` (the setup code, ADR-0048 in its decisions), `database.md` (the organisation lock and its PostgreSQL test, ADR-0048 in its decisions), the READMEs of `core/identity` and `core/db`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- On SQLite the lock is the whole database's write lock, so one organisation's lock holds back every writer until its transaction ends, and a call that waits more than the busy timeout fails with `OperationalError` (a 500).
- Nothing calls `lock_org` or the setup code yet; setting up a fresh server, in the next branch, is the first caller.
