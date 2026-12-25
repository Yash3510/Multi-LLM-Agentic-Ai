---
title: "Accounts, part 1: the role guard"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-role-guard
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the role guard

## What changed

- **Skill Approver** (`core/identity`) is the eighth role (master plan §7.27): a user can hold it like the other seven, and it grants nothing yet ([ADR-0048](../../../adr/0048-managing-accounts.md), point 7).
- **`Approved`** (`apps/server`, `deps.py`) is the dependency for every signed-in endpoint but the session and sign-out: an account with no role, which is waiting for an Admin's approval, gets 403 `approval_pending`.
- **`requires(role)`** builds on `Approved`: an approved account without the role gets 403 `forbidden`, and the error envelope names the role in a `role` key, which no other code sends. The contract shows `role` as an optional string, never null.
- Both read the roles from the database on the request (ADR-0038) and refuse before the route reads any data, writing no ledger entry. No route needs a role yet.
- **A test walks the app's routes** (`test_guard.py`): a route must need an approved account unless it is public (health, sign-in, sign-up and both setup calls) or one of the two a waiting account keeps (the session and sign-out, which still need a sign-in), so a new endpoint can't skip the check (ADR-0048, point 6).

## Why

WP-ID-02, part 1 (ADR-0048, points 6 and 7). Since sign-up, an account can exist with no role, so every endpoint but the session and sign-out must turn it away, and an endpoint that needs a role must say which. The guard and the `role` key come from the earlier `wp/WP-ID-02-people` branch, which this stack replaces, and `approval_pending` from November's build. November's `AdminOnly` and its `not_permitted` code are not ported: ADR-0048 settles on `requires(role)` and `forbidden`, whose `role` the web app's no-access page shows.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/roles.py`, `core/identity/README.md` | Skill Approver |
| `core/identity/tests/test_service.py` | the eighth role |
| `apps/server/src/fource/server/errors.py` | `ApprovalPending`, `Forbidden` and the `role` key in the envelope |
| `apps/server/src/fource/server/deps.py` | `Approved`, `requires(role)` |
| `apps/server/tests/test_guard.py` | new: the guard's answers, and the route walker |
| `apps/server/tests/test_api.py` | `forbidden` names its role; the contract's `role` key |
| `docs/architecture/` (`api`, `identity`, `overview`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, at each commit as pushed, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- Skill Approver: at `f49db0f6`, `core/identity/tests/test_service.py` gave 1 failed and 41 passed, as the role didn't exist; at `fc4ac43c`, 42 passed.
- `forbidden` naming its role: at `197be050`, `apps/server/tests/test_api.py` couldn't import `Forbidden`; at `d3bae96a`, 82 passed.
- The guard: at `293ee8af` and `69c89fbb`, `apps/server/tests/test_guard.py` couldn't import `Approved` and `requires`; at `6408c12c`, it and `test_api.py` gave 88 passed.
- Three of those first failures were only failures to import, so each piece was then broken in turn, the file put back after each run, and every break was caught: `requires` built on `SignedIn` instead of `Approved` (3 tests failed: the waiting account's and both route-walker tests); `Approved` letting an account with no role through (2: the waiting account's and the role taken away); `requires` ignoring the role (2: the missing role's and the role taken away); the envelope dropping `role` (2, one in each file).

Then `just check` at `504343b0`, one recipe at a time, on Windows 11:

- `lint`: 292 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 889 passed, 100 deselected in 173 s; the deselected ones are the PostgreSQL, Redis and MinIO tests, run apart.
- `pytest -m postgres`, what `just test-postgres` runs: 47 passed, 942 deselected in 43 s against a local PostgreSQL 18.6, the version CI uses, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows. The guard adds no PostgreSQL test of its own: it builds on `signed_in`, which `test_sign_in_end_to_end_on_postgres` exercises there. The Redis and MinIO tests have not run here; nothing they cover changed.
- `web-e2e`: on the first run 100 passed and 1 failed: on desktop, `icons fit their buttons on /ui` timed out waiting for the page's network to go quiet (`networkidle`), though the page had drawn in full, and the same test had passed in this branch's previous full run. Run again alone at the same commit: 101 passed in 2.0 min (49 desktop, 49 tablet, 3 server). The test is the web stream's, and this branch changes nothing it covers.
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files; 742 passed in 119 files, and the tools' 21 in 3. This branch changes nothing in `apps/web/` or `tools/`.

After the review (2026-12-25), two fixes to `test_guard.py`:

- A waiting account is now tested to sign out, and its token to stop working: 204, then the session answers 401 `not_authenticated` (`8b55794e`). The route walk's rule for the two routes a waiting account keeps is now "signed in and not approved", and a test shows that the walk catches either one put behind the approval check. With sign-out moved onto `Approved`, 1 test failed; with the walk's old rule, 1 failed.
- The route walk now reads every route, those of included routers too (`12c4ca1e`). FastAPI 0.143 includes routers lazily, so the walk had seen none of the app's real routes and passed with nothing to check. It now goes through `fastapi.routing.iter_route_contexts`, skips only the OpenAPI and docs pages, and lists any route it can't read, such as a WebSocket route, by type and path. Both new tests failed before the change (2 failed, 8 passed), and with it all 10 passed; with sign-out on `Approved`, 6 failed.

On a trial landing of the whole stack (`52ffcb70`), the guard, admin and settings tests gave 35 passed. `just check` at `12c4ca1e`, one recipe at a time, which covers `e76a3b02` and `d06839d8` too: every step passed (`lint`, `imports`, `repo-check`, `neutrality`, `docs`, `licences`, `secrets`, `test` and `web-e2e`); `test` gives 893 passed, 100 deselected (the PostgreSQL, Redis and MinIO tests), and `web-e2e` 101 passed. `web-lint` and `web-test` are as above.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds points 6 and 7.
- `ApprovalPending` and `Forbidden` live in the server's errors (`apps/server`), not in `core/identity`, since only the server's dependencies raise them.
- The route walker keeps the list of what may skip the guard in the test itself, so a new public endpoint means changing that list on purpose.

## Docs updated

`docs/architecture/api.md` (a new section, Roles and the guard; the `forbidden` envelope; the `approval_pending` and `forbidden` rows; `role` in the contract; eight roles for `create-user`; ADR-0048 among the decisions), `identity.md` (the guard, eight roles, what a waiting account may call), `overview.md` (identity's row), `core/identity/README.md` (eight roles), `docs/state.md`, `docs/log/README.md` (this entry's row).

After the review of branches 2 to 4, this branch, the newest, also corrects wording they left: the setup code forgives spaces and hyphens, not every dash (`first_run.py`, `identity.md`, `api.md`, ADR-0048 and its row in the ADR index, `core/identity/README.md`, branch 2's entry); the keyed address hash is kept for refused setups and sign-ups too (`service.py`, the README); a sign-up writes two ledger entries and never makes the first account (`identity.md`); and the README lists sign-up's two errors. The fixes to `identity.md`, `api.md`, ADR-0048, its row in the ADR index and two rows of `core/identity/README.md` would have conflicted with the branches above had they gone lower in the stack. The docstrings in `first_run.py` and `service.py`, the README's `record_throttled` row and branch 2's entry could have been corrected there, and are corrected here with the rest.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The route walk doesn't check WebSocket routes or mounted apps: it lists them, to be checked by hand.
- No endpoint needs a role yet, so `forbidden` meets its first real route in the next branch, the people list (`GET /api/admin/users`, for Admins).
- A waiting account can't be approved yet, from the app or the command line: role changes and `fource-server approve-user` come in later branches of this stack.
- The web app doesn't read `approval_pending` or `role` yet, and `frontend.md` still lists seven user roles; `apps/web` and its pages are the web stream's. Its no-access page can show `role` from a 403 `forbidden`, and a waiting page can follow `approval_pending`.
