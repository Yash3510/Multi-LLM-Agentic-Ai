---
title: "Accounts, part 1: the people list"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-people-list
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the people list

## What changed

- **`list_users(session)`** (`core/identity`) gives everyone in the session's organisation, active or not, by email. It sorts in Python, so SQLite and PostgreSQL give the same order whatever their collation; the organisation session confines the select, with row-level security behind it on PostgreSQL.
- **`GET /api/admin/users`** (`apps/server`, new `routes/admin.py`) is the people list, for Admins ([ADR-0048](../../../adr/0048-managing-accounts.md), point 8). It is the first route that needs a role: it takes `requires(Role.ADMIN)` from the role guard, so anyone else approved gets 403 `forbidden` with `"role": "Admin"`, and a waiting account gets `approval_pending`.
- Each person has the session's fields (`id`, `email`, `display_name`, `roles`, `org`) and the account's state: `is_active`, `locked_until`, `last_signin_at` and `created_at`. A lockout that has run out stays stored until the next sign-in clears it, so the list shows it as null. Waiting and deactivated accounts are listed too.
- The signed-in Admin comes first, then everyone else by email. Reading the list writes no ledger entry. The contract declares its 401, 403 and 503 answers in the error envelope.

## Why

WP-ID-02, part 1 (ADR-0048, point 8). Before an Admin can approve a sign-up or change someone's roles, which later branches of this stack add, they need to see who has an account. The code comes from the earlier `wp/WP-ID-02-people` branch, which this stack replaces, now on this stack's guard. November's build listed people at `/api/users`, oldest first, with `active` and no lockout; ADR-0048 settles on the earlier branch's path, order and fields instead.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/service.py`, `__init__.py`, `core/identity/README.md` | `list_users` |
| `core/identity/tests/test_service.py` | the list: by email, active or not, one organisation only |
| `apps/server/src/fource/server/routes/admin.py`, `main.py` | new: `GET /api/admin/users` |
| `apps/server/src/fource/server/deps.py` | `approved`'s docstring: the signed-in endpoints |
| `apps/server/tests/test_admin.py` | new: who may read the list, what it shows, and its contract |
| `apps/server/tests/test_postgres.py` | on PostgreSQL, an Admin sees only their own organisation's people |
| `docs/architecture/` (`api`, `identity`, `overview`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, at each commit as pushed, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- The list: at `7495f227`, `core/identity/tests/test_service.py` couldn't import `list_users`; at `7ce9e4f5`, 43 passed.
- The endpoint: at `d8bcb390` and then `cb6eaedb`, `apps/server/tests/test_admin.py` gave 3 and then 6 failed, each on a 404 or the path missing from the contract, as the route didn't exist yet; at `c967c677`, 6 passed.
- The list's first failure was only a failure to import, and each of the endpoint's was the missing route, so each piece was then broken in turn at run time, from a pytest plugin kept outside the repo, and every break was caught: `list_users` in the database's order (1 test failed: the list's own); deactivated accounts left out (2: the list's and the Admin's view); the Admin not put first (2: the Admin's view and the other organisation's); a lockout that has run out still shown (1: the lockout's); the route reading outside the organisation's session (1: the other organisation's); the guard letting any approved account through (1: the missing role's); the route writing a ledger entry (1: the no-entry test); the contract leaving out the 503 (1: the contract's). Unbroken, before and after, the 7 tests passed.
- On PostgreSQL, a test from the earlier branch, added after the route (`7e36f30d`): an Admin sees only their own organisation's people, and their sign-in writes `last_signin_at` through the app role. With the route reading outside the organisation's session, from a pytest plugin kept outside the repo, it failed (`assert [] == ['admin@examp...@example.com']`: row-level security shows nothing there); unbroken, before and after, it passed.

Then `just check` at `bbd1758c`, one recipe at a time, on Windows 11:

- `lint`: 295 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 896 passed, 100 deselected in 209 s; the deselected ones are the 47 PostgreSQL tests at that commit, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs, at `7e36f30d`, with the test above: 48 passed, 949 deselected in 52 s against a local PostgreSQL 18.6, the version CI uses, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows. The Redis and MinIO tests have not run here; nothing they cover changed.
- `web-e2e`: on the first run 100 passed and 1 failed: on tablet, `icons fit their buttons on /ui` timed out waiting for the page's network to go quiet (`networkidle`), as it did once on desktop in the role guard's first run. Run again alone at the same commit: 101 passed in 2.3 min (49 desktop, 49 tablet, 3 server). The test is the web stream's, and this branch changes nothing it covers.
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files; 742 passed in 119 files, and the tools' 21 in 3. This branch changes nothing in `apps/web/` or `tools/`.

The commits that followed `bbd1758c` before the review add the PostgreSQL test above and change only docs. At the tip, `lint`, `imports`, `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass again, and so does `tools/docs_check.py --base d06839d8`, the branch below, with the rules CI applies to a branch.

After the review, `just check` at `208922e2`, one recipe at a time, on Windows 11:

- `lint`: 296 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 896 passed, 101 deselected in 158 s; the PostgreSQL, Redis and MinIO tests are deselected, and `pytest -m postgres` was not part of this run.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run in this worktree; their run for this stack is the one above, at `0d542b27`.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 8.
- `PersonOut` extends the session's `UserOut`, so the list and the session name a person's fields the same way.
- The route puts the Admin first after `list_users` returns the list by email, with a stable sort, so `list_users` itself doesn't depend on who is asking.

## Docs updated

`docs/architecture/api.md` (the people list's row and details; the guard's first route), `identity.md` (`list_users`; the first route that needs a role), `overview.md` (identity's row), `core/identity/README.md` (`list_users`), `docs/state.md`, `docs/log/README.md` (this entry's row).

After the review of branch 6, this branch, the newest, also corrects two lines of `api.md` and the stack's sentence in `docs/state.md`, where a fix on branch 6 would conflict when the stack lands: branch 7 rewrote one of the two lines, next to the other, and each branch extends the stack's sentence. The setup state's `first_account` lets a client show the setup form, which the web app doesn't call yet; setup's 429 uses sign-up's words and only its 503 is its own; and the sixth branch's sentence says nothing shows the setup code until the stack's last branch.

After the review of this branch, `208922e2` corrects `identity.md` and the docstring of `approved` (`deps.py`), which said every endpoint but the session and sign-out needs an approved account, though health, sign-in, sign-up and both setup calls need no account at all. As ADR-0048 point 6 and the API page do, the identity page now says "Every signed-in endpoint but the session and sign-out needs an approved account", and the docstring that of the signed-in endpoints a waiting account may only read its own session and sign out. The identity page's sign-up bullet says the same as before; it is left to the sign-up switch's branch, which changes that line.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The list has no paging or search: every account in the organisation comes back in one answer.
- An Admin can see a waiting account but can't approve it yet: role changes (`PATCH /api/admin/users/{id}`), `fource-server approve-user` and the switch that turns sign-up off from the app come in later branches of this stack.
- The web app's People list still reads its stand-in data. Its `listUsers()` ([web data contract](../../../architecture/web-data-contract.md)) can now read this route, whose fields differ from the stand-in's `AdminUser`: a list of `roles` rather than one role, and `created_at` and `last_signin_at` rather than joined and last-active times. `apps/web` and its pages are the web stream's.
