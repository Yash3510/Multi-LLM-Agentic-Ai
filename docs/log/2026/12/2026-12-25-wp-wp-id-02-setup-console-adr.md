---
title: "Accounts, part 1: the setup code on the console"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-setup-console-adr
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the setup code on the console

## What changed

- **`fource-server setup-code`** (`just setup-code`) prints the setup code of `FOURCE_ORG` alone on stdout while setup is open (exit 0), so a script can capture it. Once any account exists, before `just migrate`, or when the database can't be read, it prints one line on stderr instead and exits 1, naming a database error by its class only. It writes no row.
- **`fource-server serve`** prints one line with the code while setup is open, before Uvicorn starts, so the restarts of `--reload` don't repeat it. The line goes to stdout, never through logging, and is flushed, as a journal or `docker logs` would otherwise hold it back. With setup closed, or a database that isn't migrated, can't be read or doesn't answer within 5 seconds, it prints nothing and starts as before.
- **The API page** gains two sections: the known limits of accounts, and, for the frontend owner, which endpoint serves each account call of the web app and what differs.
- With this, part 1 of managing accounts is built: all thirteen branches of the stack.

## Why

A fresh server is to be set up from the browser, but only by someone who can read its console: the project lead asked for that on 2026-11-17, and [ADR-0048](../../../adr/0048-managing-accounts.md), point 2, says where the code is shown. `POST /api/setup` has asked for the code since the stack's sixth branch, and until now nothing showed it, so the first account could only come from `fource-server create-user`.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/setup_commands.py`, `cli.py` | the `setup-code` command and the line `serve` prints |
| `apps/server/tests/test_setup_commands.py` | the command's output and refusals; the line, when it shows, and what never stops `serve` |
| `justfile`, `apps/server/README.md` | `just setup-code` |
| `docs/architecture/` (`api`, `identity`, `repository`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, or, where the code was already there, against that code broken on purpose, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- The command: 4 tests failed before it existed (`invalid choice 'setup-code'`), and passed with it.
- A database error named by its class: 2 tests failed before the code; with it, the file's 8 tests of the time passed.
- The line `serve` prints: 2 tests failed before it (nothing was printed). With the line but no flush, the flush test failed and the other 15 passed; with the flush, all 16.
- The 5-second bound: its test failed before the bound (the line came late) and passed with it. Against a closed local PostgreSQL port `serve`'s check then returned after 5.0 s, where a bare psycopg connect to that port gave up after 130 s.
- Broken on purpose, each then restored: without the check that setup is open, 2 tests failed; with the code printed to stderr, 1; without the flush, 1; without `serve`'s call, 2; with an unreadable database left to stop `serve`, 5; with the error's text printed, 2.
- The real `fource-server` on a throwaway SQLite database, its output piped: `setup-code` before `migrate` exited 1 with one line on stderr; after it, it exited 0 with the code alone; `serve`'s first line on stdout held the same code, read while the server ran, and held it once.

A review before pushing read all 356 changed lines and confirmed three small findings, all fixed:

- `setup-code` ended in a traceback when the SQLite folder couldn't be made, and on a file that isn't a database, where it quoted the statement and its parameters. Both are now one line naming the error's class (`ebd5244a`): the 2 new cases failed before the code, then the file's 19 tests passed; with `OSError` taken out, 1 failed.
- The module's docstring and `api.md` said `setup-code` only reads. On SQLite, opening a database file that is missing creates it, empty; both now say it writes no row (`099a5a13`).
- `api.md` said a waiting account can't be declined or deleted "yet", though people are never deleted (`b6b5efa5`).

Then `just check`, one recipe at a time, on Windows 11, on the code of `b6b5efa5` (run before the rebase onto the entry of the branch below, which added only docs):

- `lint`: 309 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 993 passed, 110 deselected in 173 s; the deselected ones are the 57 PostgreSQL tests and the 53 Redis and MinIO tests, none of which ran.
- `pytest -m postgres` was not run for this branch, which adds no PostgreSQL test; the run at `871035df`, the code of the branch below, passed all 57.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server), once the web packages were linked into this worktree; the first try, without them, failed at once.
- `web-lint` and `web-test` were not run in this worktree, where ESLint follows the linked `node_modules` and hangs. They ran once for this stack, in the main checkout at `0d542b27`; this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land: all thirteen branches merge in order on `4ce-core` with no conflict (simulated with `git merge-tree`).

The commit after `b6b5efa5` changes only docs: this entry, the state page and the log index. At the tip, `tools/docs_check.py --base 475f3798`, the branch below, passes with the rules CI applies to a branch.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds the two console readers of point 2. No new ADR: point 2 and the consequences already cover them.
- **A module of its own,** `setup_commands.py`: `cli.py` gains only the command's entry, an import and the two calls.
- **`serve` waits at most 5 seconds for the code.** A database that never answers holds the driver far longer, and start-up makes its own connection next, so reading the code must not double that wait.
- **Printed, never logged,** as logs may be shipped elsewhere.

## Docs updated

`docs/architecture/api.md` (`serve`'s and `setup-code`'s rows, setup's details, the quick start, known limits, connecting the web app), `identity.md` (where the code is shown and who can read it; people are never deleted; the shared budget behind a proxy), `repository.md` (`just setup-code`), `apps/server/README.md` (the recipe), `docs/state.md` (the thirteenth branch; the sixth's sentence no longer says the first account still comes from `create-user`), `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The web app can't set up a server yet.** `createFirstAccount` takes no setup code, so it needs a `code` parameter and the first-run form a field for it. The server source maps an account with no role to `user`, where it should be `pending`, with a waiting page for 403 `approval_pending`. Both are the frontend owner's, with the rest of [connecting the web app](../../../architecture/api.md#connecting-the-web-app).
- `setup-code` and `serve`'s check have not run against a real PostgreSQL: a missing table, a missing column and an unreadable database are tested with faked driver errors.
- `serve` prints no code when the database takes more than 5 seconds to answer. `setup-code` has no such bound and waits as long as the driver does.
- Whoever can read the server's console output can set up a fresh server. This and the other [known limits of accounts](../../../architecture/api.md#known-limits) are on the API page.
- An existing install takes sign-up requests after upgrading, unless `FOURCE_SIGNUP` is `off` or an Admin turns sign-up off.
- After part 1, ADR-0048 names what comes next: an Admin adding a person, changing a display name, stopping someone signing in and clearing a lockout early, and passwords. The guards for pack roles wait for the pack loader.
