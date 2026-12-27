---
title: "Accounts, part 1: the Admins' sign-up switch"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-signup-switch
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the Admins' sign-up switch

## What changed

- **Migration `0009`** adds `org_settings`, each organisation's settings, today only `signup` (`approval` or `off`, which a `CHECK` enforces). An organisation has at most one row (`org_id` is unique), made the first time an Admin changes a setting; until then each setting has its default. On PostgreSQL the table is under forced row-level security, with `SELECT`, `INSERT` and `UPDATE` for the app role and no `DELETE`.
- **The switch, in `core/identity`:** `org_signup(session)` gives the organisation's switch (`approval` while there is no row). `set_signup(session, value, by=)` changes it under the organisation lock, reading the acting Admin again once the lock is held (`Forbidden`, naming the role, if they are no longer an active Admin), and records each change as `config.change` with refs `field` (`signup`) and `value`; setting the value it already has writes nothing. `sign_up` is refused with `signup_closed` while the organisation has sign-up off, even when `FOURCE_SIGNUP` is `approval`, and the refusal is recorded as the others are (`identity.signup.refused`, reason `signup_closed`).
- **`GET` and `PATCH /api/admin/settings`** (Admins only; the change needs the CSRF header) give `{"signup", "server_signup"}`: the organisation's switch, and `FOURCE_SIGNUP`, which the app can't change. The change takes `{"signup"}` and answers as the read does. Both answer 503 `setup_incomplete` until `just migrate` has made the table.
- **`GET /api/setup`** offers sign-up only while the switch and `FOURCE_SIGNUP` are both `approval`.
- The migration environment names the settings model, as it names each model.

## Why

The owner decided on 2026-12-23 that sign-up is on by default, people asking and an Admin approving, and that an Admin must be able to turn it off from the app. On 2026-12-25 the owner chose where the switch lives: a settings table per organisation under row-level security, read and changed with `GET` and `PATCH /api/admin/settings`, each change recorded as `config.change`, with `FOURCE_SIGNUP=off` still the server's upper limit ([ADR-0048](../../../adr/0048-managing-accounts.md), points 1 and 5). The screen that shows the switch is the frontend owner's.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/migrations/versions/0009_create_org_settings.py`, `migrations/env.py` | the settings table |
| `core/identity/src/fource/identity/models.py`, `accounts.py`, `__init__.py`, `core/identity/README.md` | `OrgSettings`, `Signup`, `org_signup`, `set_signup`; sign-up refused while the switch is off |
| `core/identity/tests/test_signup_switch.py` | the switch: its default, who changes it, its record, sign-up refused, one per organisation |
| `apps/server/src/fource/server/routes/admin.py`, `routes/first_run.py` | the two settings calls; setup's state |
| `apps/server/tests/test_settings.py`, `test_migrate.py`, `test_postgres.py` | the calls, the migration, and on PostgreSQL the table's isolation and the lock |
| `docs/architecture/` (`api`, `identity`, `database`), `docs/adr/0048-managing-accounts.md`, `docs/adr/README.md`, `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- The switch in identity: before its code, `test_signup_switch.py` stopped at its import, as `Signup` didn't exist yet; with the code, the identity and migration tests gave 128 passed.
- Migration `0009`: its test passed with the migration as written, and failed with the `CHECK` taken out, and again with the unique constraint taken out.
- The calls: before the endpoints, the 10 tests of `test_settings.py` failed; with them, the server tests gave 229 passed, 52 deselected.
- On PostgreSQL: the table's two isolation tests passed, and both failed with row-level security taken off, and again with `DELETE` granted. The two race tests, which change the switch through `PATCH` while another transaction holds the organisation lock, passed; with the lock taken out of `set_signup` both failed, and with the acting Admin read before the lock, the second one did.
- The migration environment naming the model: the migration tests gave 10 passed.

A review before pushing confirmed six findings. Five are fixed on this branch:

- The two settings calls answered 500 on a database migrated only to `0008`: the guard reads only users, so an Admin's token got through to a table that wasn't there. They now run under `migrated()`, as setup's state does (`d3be4a2d`). The new test, on a database at `0008`, covers both calls, setup's state and sign-up: it failed first; then the 11 tests of `test_settings.py` passed; with the change call left unwrapped, 1 failed.
- No test set the switch to `approval` on an organisation with no settings row, so the no-op check's default half never ran. One does now (`4661bc26`): it passed as written, and failed with that half dropped.
- The race tests' probe counted ungranted locks across the whole server, so a wait in another test run's database could end its loop early and let both tests pass without the lock. It now counts only the sessions of the test's own database (`c4ed8142`): both passed on PostgreSQL 18, and both failed with the lock taken out of `set_signup`.
- Four docs lines were stale and the ADR index row didn't record point 1's amendment (`8fb17437`): the switch's calls before `0009`, `not_found` among the role-change refusals, the sign-up line's signed-in endpoints, and what the PostgreSQL tests cover.
- The two largest commits, of 146 and 174 lines, were each split in two before pushing; the branch's tree didn't change.

The sixth is not changed: the branch is about 700 changed lines before this entry, well over the 400 or so AGENTS.md asks. The natural split, the identity switch with its migration first and the calls after, was weighed and left, to keep the stack to its thirteen branches.

Then `just check` at `8fb17437`, one recipe at a time, on Windows 11:

- `lint`: 302 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 938 passed, 107 deselected in 181 s; the deselected ones are the 54 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs, at `8fb17437`: 53 passed and 1 failed in 42 s, against a local PostgreSQL 18.6. The one that failed, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, is a jobs test and touches nothing this branch changes: one of two workers queued a second occurrence of an hourly job. It failed the same way once before on this stack, on 2026-12-23, and passed in each of three runs straight after; it is listed below.
- `web-e2e`: 101 passed in 1.8 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`; this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land: branches 1 to 11 merged on `origin/4ce-core` in order with every review fix (`3eb2d082`, built with `git merge-tree`) gave 963 passed, 108 deselected in `just test`, and 55 passed in `pytest -m postgres`, the jobs test among them.

The commit after `8fb17437` changes only docs: this entry, the state page and the log index. At the tip, `tools/docs_check.py --base 9dcac6ba`, the branch below, passes with the rules CI applies to a branch.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 1's settings table and point 5's switch, as the owner chose on 2026-12-25; the ADR's point 1 and its index row record that choice.
- **A table of its own, per organisation.** An Admin is an Admin of one organisation, sign-up makes accounts in one, and each organisation has its own ledger chain to record the change in. A column on `orgs` would need `UPDATE` on a table without row-level security, which the app role can today only read (the organisation lock relies on that); a server-wide table would be the first writable table outside an organisation.
- **No row until the first change,** so nothing needs filling in on upgrade, and setting the value the switch already has writes nothing.
- **`FOURCE_SIGNUP` stays the server's upper limit:** its `off` always wins, so an operator's hard off holds whatever an Admin does.
- **The acting Admin is read again under the lock,** as for a role change, so an Admin whose role was taken a moment before can't change the switch.
- **One refusal for both offs:** sign-up answers `signup_closed` whether the server or the organisation has it off.

## Docs updated

`docs/architecture/api.md` (the two calls' rows and details, setup's state, `signup_closed`'s row, `FOURCE_SIGNUP`'s line, migrating first, `not_found` among the role-change refusals), `identity.md` (a section on the sign-up switch; `sign_up`; the `config.change` row), `database.md` (`0009`; what needs PostgreSQL), `docs/adr/0048-managing-accounts.md` (point 1), `docs/adr/README.md` (the 0048 row), `core/identity/README.md` (`org_signup`, `set_signup`), `docs/state.md`, `docs/log/README.md` (this entry's row).

The `updated:` date on line 6 of `identity.md` is left as it is: fixes on lower branches changed it, so changing it here too would conflict when the stack lands.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The switch's screen is the frontend owner's: `GET` and `PATCH /api/admin/settings` with `{"signup", "server_signup"}`; `signup_closed` now also answers while an Admin has sign-up off, and `/api/setup`'s `sign_up` follows the switch.
- The settings table holds only the switch; later settings add columns to it.
- A jobs test, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, fails now and then on PostgreSQL (above): two workers racing for an hourly job can leave a second occurrence queued. It is outside WP-ID-02 and unchanged here.
- Still to come in this stack: taking over a waiting account (`create-user --replace-waiting`) and the setup code on the console.
