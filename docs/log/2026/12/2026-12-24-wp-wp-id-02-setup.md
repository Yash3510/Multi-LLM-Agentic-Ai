---
title: "Accounts, part 1: setting up a fresh server"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-24
branch: wp/WP-ID-02-setup
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, core/ledger, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: setting up a fresh server

## What changed

- **`setup_open(session)`:** setup is open while the organisation has no user at all, active or not, and closes for good once any user exists, however it was made ([identity](../../../architecture/identity.md#setting-up-a-fresh-server)).
- **`set_up(session, code=, email=, password=, display_name=, secret=, ttl=, address=)`** makes the organisation's first user, an Admin, and signs them in with `start_session`. It takes the organisation lock first, so of two setups at once one makes the admin and the other gets `setup_done`. The `identity.user.create` entry names the new user and `via` `setup`.
- **Refusals:** once a user exists, `setup_done` (409) whatever the code, so a closed setup tells nothing about a code. A wrong code is `setup_code_wrong` (403) and writes `identity.setup.refused` (actor `anonymous`, no refs, the client address only as its keyed hash), committed before the error is raised. A weak password or an invalid email leaves setup open and records nothing.
- **Ledger:** the entry type `identity.setup.refused`.

## Why

WP-ID-02, part 1 (ADR-0048, point 3). A fresh server gets its first Admin from the browser, but only from someone who can read the setup code on the server's console. The endpoint that calls `set_up` comes later in this stack.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/first_run.py`, `errors.py`, `__init__.py` | `setup_open`, `set_up`, `SetupDone`, `SetupCodeWrong` |
| `core/ledger/src/fource/ledger/chain.py` | `EntryType.SETUP_REFUSED`, citing ADR-0048 for the accounts types |
| `core/identity/tests/test_first_run.py`, `apps/server/tests/test_postgres.py` | setup on SQLite, and two setups at once under the app role on PostgreSQL |
| `docs/architecture/` (`identity`, `ledger`, `database`, `api`), `core/identity/README.md`, `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test but the PostgreSQL one was seen failing before the code that makes it pass, run with `.venv\Scripts\python.exe -m pytest <files> -q -p no:cacheprovider -m "not postgres and not redis and not minio"` (the selection `just test` makes) at each commit as pushed:

- Setup stays open until a user exists, and makes the first Admin: `core/identity/tests/test_first_run.py` stopped at a collection error at `9b820c17`, since `set_up` doesn't exist yet.
- A wrong setup code, a closed setup, a weak password and two setups at once: the same file stopped at a collection error at `bc39f631`, since `SetupCodeWrong` doesn't exist yet. At `04e8694f`, with the code, `core/identity/tests` 94 passed.
- Two setups at once on PostgreSQL comes after the code, as it did in November, so after this branch's review it was run with `set_up`'s lock replaced by a function that does nothing, from a pytest plugin kept outside the repo (`.venv\Scripts\python.exe -m pytest apps/server/tests/test_postgres.py -m postgres -k two_setups -p win_selector_loop -p <that plugin> -p no:cacheprovider`, against the local PostgreSQL below): both setups made an Admin (`['SignedIn', 'SignedIn'] == ['SetupDone', 'SignedIn']` failed). Unbroken, it passes.
- Two tests came after the review, and after the code: the first Admin's token and password work (`8a5bf09f`), and another organisation's user leaves setup open (`cd582cf7`). Each passes, so `set_up` and `setup_open` were then broken at run time from a script kept outside the repo, and `core/identity/tests/test_first_run.py` caught every break: a different password stored, a token signed with another secret, and a token that lasts longer each failed the first Admin's test, and an open check that looks at every organisation failed the other organisation's (1 failed and 30 passed each time).

Then `just check` at `c93a141e`, one recipe at a time, on Windows 11:

- `lint`: 283 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass. `just docs` runs without `--base`, so it skips the rules for a branch (one work-log entry, drift, ADRs); after the review, `.venv\Scripts\python.exe tools/docs_check.py --base fada0d98` ran them at this branch's tip, and passed.
- `test`: 856 passed, 100 deselected in 151 s; the deselected ones are the 47 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs: 47 passed in 35 s against a local PostgreSQL 18.6, the version CI uses, this branch's test of two setups at once among them. On Windows psycopg's async mode needs asyncio's selector event loop, so they ran with a local plugin that sets it; on Linux, where CI runs them, it is the default. The Redis and MinIO tests have not run here; this branch touches neither.
- `web-e2e`: 101 passed in 1.9 min: 49 desktop, 49 tablet, and the `server` project's 3 against this branch's server.
- `web-lint`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files. `web-test`: 742 passed in 119 files, and the tools' 21 in 3. These two ran once for this stack, in the main checkout at `0d542b27`, an earlier build of it: this branch changes nothing outside `core/`, `apps/server/` and `docs/`, so `apps/web/` and `tools/` are the same there byte for byte.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 3 in `core/identity` and defines the first of the proposed entry types (point 13), `identity.setup.refused`.
- The November build cited its own record as ADR-0047 in the ledger's docstring; trunk's ADR-0047 is the gitleaks exception, so the docstring cites ADR-0048.

## Docs updated

`docs/architecture/identity.md` (setting up a fresh server, the two ledger rows), `ledger.md` (the new type and its keyed hash), `database.md` (the lock's first user and the PostgreSQL setup test), `api.md` (`setup_done` and `setup_code_wrong` in the error table), `core/identity/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing reaches `set_up` over HTTP yet; `GET` and `POST /api/setup`, `fource-server setup-code` and the code on `serve`'s console come later in this stack.
- The setup code stays valid until setup is done, so whoever reads the server's console until then can set it up (ADR-0048).
