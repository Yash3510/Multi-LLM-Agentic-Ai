---
title: "Accounts, part 1: role changes"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-set-roles
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, core/ledger, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: role changes

## What changed

- **`set_roles(session, user_id, roles, *, by)`** (`core/identity`) sets a person's roles: any of the eight, each kept once in the eight's order, or none ([ADR-0048](../../../adr/0048-managing-accounts.md), point 9). It takes the organisation lock first, so role changes take turns. Then it reads the acting Admin again, who must still be an active Admin (`Forbidden`, 403), reads the person afresh (`UserNotFound`, 404 `not_found`, for anyone outside the organisation), and refuses a change that would leave no active Admin (`LastAdmin`, 409); a deactivated Admin doesn't count.
- Each change writes **`config.change`**, a new entry type in `core/ledger`: the acting Admin as actor, and the refs `user`, `field` (`roles`) and `value`, the new roles in the eight's order separated by commas, empty for none. The roles a person already holds write nothing, in whatever order they are stored.
- **`PATCH /api/admin/users/{id}`** (`apps/server`, `routes/admin.py`) takes `{"roles": [...]}`, for Admins, and answers with the person as the people list shows them. A role that isn't one of the eight, or an id that isn't a UUID, is 422 `validation_failed`. The contract declares its 401, 403, 404, 409, 422 and 503 answers in the error envelope.
- **`Forbidden`** moves from the server's errors to `core/identity`, so a role change refuses in the guard's words; the guard raises the same class.

## Why

WP-ID-02, part 1 (ADR-0048, point 9). The people list shows who has an account; with this an Admin can approve a sign-up, by giving the waiting account a role, and change anyone's roles. The plan the owner approved on 2026-12-22 gives the change three optional fields (display name, roles, can sign in), each recorded as one `config.change`; ADR-0048 narrows it to roles for now. The plan also names the race the lock is for, with a PostgreSQL test: two Admins demoting each other at once can't both succeed, or the organisation would be left with no Admin.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/accounts.py`, `errors.py`, `__init__.py`, `core/identity/README.md` | `set_roles`; `LastAdmin` and `UserNotFound`; `Forbidden`, moved from the server |
| `core/identity/tests/test_roles.py` | new: what a role change keeps, refuses, reads afresh and records |
| `core/ledger/src/fource/ledger/chain.py` | the entry type `config.change` |
| `apps/server/src/fource/server/routes/admin.py` | `PATCH /api/admin/users/{id}` |
| `apps/server/src/fource/server/errors.py`, `deps.py`, `apps/server/tests/test_api.py` | `Forbidden` now comes from `core/identity` |
| `apps/server/tests/test_admin.py` | who may change roles, what the answer and the ledger show, the refusals and the contract |
| `apps/server/tests/test_postgres.py` | on PostgreSQL, two Admins taking each other's Admin role take turns |
| `docs/architecture/` (`api`, `identity`, `ledger`, `overview`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, at each commit as pushed, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- The role change: at `6b55cebf`, `core/identity/tests/test_roles.py` couldn't import `Forbidden` from `fource.identity`, and at `755185d2`, which moves it there, `LastAdmin`; at `d97a3f7e`, 8 passed. The move changed no behaviour: with that file left out, the server and identity tests gave 308 passed, and pyright 0 errors.
- The endpoint: at `89d55a98`, `apps/server/tests/test_admin.py` gave 9 failed, each on the missing route, and 6 passed (the people list's); at `c02d6549`, 15 passed.
- Those first failures were only a failure to import and a missing route, so each piece was then broken in turn at run time, from a pytest plugin kept outside the repo, against the 23 tests of the two files. Every break but one was caught: the roles kept in the order given (4 tests failed); no check of the acting Admin (2); a deactivated Admin let through (1); the acting Admin, or the person, taken from the session's memory instead of read afresh (1 each); an unknown person not refused (3); an entry for no change (3); no check for the last Admin (2); deactivated Admins counted (1); the entry naming `system` (2); no entry (3); the guard letting any approved account through (2); the route acting as the person changed (4); the contract leaving out the 404 (1). Taking the lock away broke nothing on SQLite, where these tests don't race: the PostgreSQL test below is for that. Unbroken, before and after, the 23 passed.
- At `1eb8e562`, a ninth identity test: taking every role away is recorded as any change is. With an empty list treated as no change, it failed; unbroken, the 9 passed.
- On PostgreSQL, at `cbc5903e`: another transaction takes Bob's Admin role under the organisation lock and holds the lock until Bob's own request, taking Ada's, is seen waiting on it in `pg_locks`. Bob is then refused with `forbidden`, and Ada stays an Admin. Broken from a plugin kept outside the repo: with no lock it failed with `assert (200, ['Viewer'], ['Viewer']) == (403, ['Admin'], ['Viewer'])`, both changes made and no Admin left; with the acting Admin read before the lock, with `(409, ['Admin'], ['Viewer'])`, refused as the last Admin's change rather than as no Admin's. Unbroken, before and after, it passed.

Then `just check` at `30b2c6e9`, one recipe at a time, on Windows 11:

- `lint`: 297 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 914 passed, 102 deselected in 219 s; the deselected ones are the 49 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs, at `cbc5903e`: 49 passed, 966 deselected in 55 s against a local PostgreSQL 18.6, the version CI uses, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows. The Redis and MinIO tests have not run here; nothing they cover changed.
- `web-e2e`: 101 passed in 2.5 min (49 desktop, 49 tablet, 3 server), on the first run.
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files; 742 passed in 119 files, and the tools' 21 in 3. This branch changes nothing in `apps/web/` or `tools/`.

The commit that followed `30b2c6e9` before the review changes only docs: this entry, the state page and the log index. At the tip, `lint`, `imports`, `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass again, and so does `tools/docs_check.py --base 45917f90`, the branch below, with the rules CI applies to a branch.

After the review, three fixes:

- `f176aa75`: a role change for someone not in the organisation is 404 `not_found`, as the approved design has it; the branch had answered `user_not_found`. The three tests that expect the code failed first (3 failed, 21 passed); with the fix, the roles, admin and API tests gave 106 passed. The API page's error table has one row for `not_found`, for an unknown path and a role change alike. The API page's role-change details and the identity page's refusals name the code on lines that later branches change, so they are left to those branches.
- `fff677d7`: roles stored out of order or twice are held all the same. `create_user` keeps roles as typed, so saving an account's own roles could write a `config.change` entry for no change; they are now compared as sets. The new test failed first (1 failed, 9 passed); with the fix, the roles and admin tests gave 25 passed.
- `8a1a22ac`: the refusal test now pins that the guard refuses a non-Admin's role change before the route runs, as `set_roles` refuses with the same 403. It passed as written (1 passed); with the route on `Approved` instead of `Admin`, it failed (1 failed, 14 passed).

Then `just check` at `8a1a22ac`, one recipe at a time, on Windows 11:

- `lint`: 298 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 915 passed, 102 deselected in 178 s; the PostgreSQL, Redis and MinIO tests are deselected, and `pytest -m postgres` was not part of this run.
- `web-e2e`: 101 passed in 1.8 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run in this worktree; their run for this stack is the one above, at `0d542b27`.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 9's role change from the people list. `fource-server approve-user`, which point 9 puts through the same function, comes in a later branch of this stack.
- **`Forbidden` moves to `core/identity`.** The role guard's entry kept it in the server because only the server's dependencies raised it. `set_roles` now raises it too, when the acting Admin is no longer an active Admin once the lock is held, and that answer should read as the guard's: 403, naming the role.
- **Not found, rather than forbidden, for another organisation's person:** `not_found` (404) for any id that isn't a person in the organisation, so the answer says nothing about other organisations. The approved accounts design gives this call that code, and its build plan gives `UserNotFound` it.
- **No change, no entry:** the roles a person already holds write no `config.change`, as nothing changed.
- **`value` is the new roles joined by commas** (no role's name holds one), in the eight's order, empty for none: refs hold short strings.
- **An empty list is a choice:** the Admin picks among the eight each time (point 9), none included, which leaves the account waiting for approval, as a new sign-up is.
- **Only `roles` for now,** as ADR-0048 narrows the change; the approved plan's display name and can-sign-in fields wait.

## Docs updated

`docs/architecture/api.md` (the route's row and details; `not_found` and `last_admin`), `identity.md` (a section on changing roles; the `config.change` row; the decisions line), `ledger.md` (`config.change` among the accounts types, ADR-0048 point 13), `overview.md` (identity's row), `core/identity/README.md` (`set_roles`; the errors), `docs/state.md`, `docs/log/README.md` (this entry's row).

Line 6 of `identity.md` and `ledger.md`, their `updated:` date, is left as it is: the fixes on branches 2 and 4 changed it, so changing it here too would conflict when the stack lands. With branch 4 merged, `ledger.md` reads 2026-12-24, though `config.change` is listed from this branch on.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- One person at a time, and the answer is the person, without the ledger entry it wrote.
- `create-user` keeps roles as typed, in their order and with any repeats, until a role change rewrites them in the eight's order.
- `fource-server approve-user`, the Admin's sign-up switch, taking over a waiting account and the setup code on the console come in later branches of this stack. The switch waits on where the setting is kept, which is the owner's decision, so this branch, after it in the plan, came first.
- The web app's Access roles tab still reads its stand-in data. Its `setAccessRoles(id, roles)` ([web data contract](../../../architecture/web-data-contract.md)) can now call this route with `{"roles": [...]}`. The answer is the person as the people list shows them, not the stand-in's ledger entry, and the last Admin is refused with 409 `last_admin`; `setLocked` has no route yet. `apps/web` and its pages are the web stream's.
