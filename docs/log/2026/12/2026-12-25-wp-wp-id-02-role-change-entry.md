---
title: "Accounts, part 1: the role change names its ledger entry"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-role-change-entry
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, apps/server, docs]
tags: [4ce, log, identity]
---

# Accounts, part 1: the role change names its ledger entry

## What changed

- **`PATCH /api/admin/users/{id}`** answers with every field of a listed person plus `ledger`: the number (`seq`) of the `config.change` entry the change wrote, or `null` when the person already held exactly the roles sent, so nothing was written. The field is always there. What the call accepts and how it refuses are unchanged.
- **`set_roles`** (`core/identity`) returns the person and that number, or `None`, where it returned the person alone. The number comes from the entry `append` gives back, so nothing reads the ledger a second time. `fource-server approve-user` ignores it.

## Why

WP-ID-02, part 1, a follow-up to [role changes](2026-12-25-wp-wp-id-02-set-roles.md), whose entry lists the missing number as a known limit. The web app's Access roles tab is to say which ledger entry recorded a change, and on 2026-12-25 the owner decided that the server returns the number.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/accounts.py`, `core/identity/README.md` | what `set_roles` returns |
| `apps/server/src/fource/server/routes/admin.py`, `cli.py` | the answer's `ledger` field; `approve-user` takes the new return |
| `core/identity/tests/test_roles.py`, `apps/server/tests/test_admin.py` | the number on a change, and none when nothing changed |
| `apps/server/tests/test_postgres.py` | the same over the route on PostgreSQL |
| `docs/architecture/` (`api`, `identity`), `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of the number were written before the code, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- At `1f6ab504`, before the code, `core/identity/tests/test_roles.py` and `apps/server/tests/test_admin.py` gave 10 failed, 17 passed. With the code, `core/identity` and `apps/server` gave 405 passed, 57 deselected.
- Broken on purpose, each then restored: with `entry.seq - 1` returned, the number's test failed in the package and in the API (2 failed, 25 passed); with 1 returned for unchanged roles, both unchanged tests failed (2 failed, 25 passed).
- The PostgreSQL test was added after the code (`862deb02`), so it was run against broken code: with `entry.seq + 1` returned it failed with `assert (200, 5) == (200, 4)`.

A review before pushing read all 87 changed lines of the branch as it then stood and found four small things. Two are fixed: the package's README didn't say what `set_roles` now returns (`3f617629`), and no PostgreSQL test checked the number of a change that succeeds (`862deb02`). The other two came from the review fixes on the set-roles branch, which this branch didn't have; the merge below settles both.

Then, at `3f617629`, on Windows 11, one recipe at a time:

- `lint`: 311 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 993 passed, 111 deselected in 219 s; the deselected ones are the 58 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs: 58 passed, 1046 deselected in 56 s against a local PostgreSQL 18.6, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows.
- `web-e2e`: 101 passed in 2.2 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the thirteen branches below merge in order on `4ce-core` with no conflict, and this one then conflicted in `accounts.py`, so it couldn't land yet.

**The merge.** The role changes' review fix (`fff677d7`, on that branch's tip `ee1dbe5c`, which this branch's base doesn't have) changed the comparison in `set_roles` on the line above the `return` changed here. `4aaf3413` merges `ee1dbe5c` in, as the sign-up switch took in the approval fixes, and keeps both edits: `set(granted) == set(user.roles)` and `return user, None`. It also brings that branch's 404 `not_found`, which `api.md` already gives. Then, at `4aaf3413`:

- `core/identity` and `apps/server`, the `just test` selection: 406 passed, 58 deselected. pyright 0 errors; ruff clean.
- `lint`: 312 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 994 passed, 111 deselected in 215 s.
- `pytest -m postgres`: 58 passed, 1047 deselected in 63 s.
- `web-e2e`: the first run had 100 passed and 1 failed. `icons.spec.ts` on `/ui` (desktop) timed out after 30 s in `waitForLoadState('networkidle')`, with the page already drawn. This branch changes nothing in `apps/web/`, and the same test passed at `3f617629`. The rerun gave 101 passed in 2.0 min.
- The stack as it would land: all fourteen branches merge in order on `4ce-core` with no conflict.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, point 9. No new ADR: the change adds one field to an answer.
- **A flat answer,** not `{person, ledger}`: what a client already reads from the answer stays where it was.
- **`null`, not a missing field,** when nothing was written, so a client can tell "no entry" from a server that doesn't say.

## Docs updated

`docs/architecture/api.md` (the route's row and details, a section on the answer with an example, the `setAccessRoles` row), `identity.md` (what `set_roles` returns), `core/identity/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- `icons.spec.ts`'s `/ui` test can time out while it waits for the network to go quiet (above). This happened once here, and the web app is unchanged by this branch.
- The web app doesn't read `ledger` yet: its Access roles tab still shows stand-in data.
- `PATCH /api/admin/settings` records `config.change` too and answers without its number.
