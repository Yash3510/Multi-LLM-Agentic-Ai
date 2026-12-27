---
title: "Accounts, part 1: taking over a waiting account"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-takeover
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, core/ledger, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: taking over a waiting account

## What changed

- **Migration `0010`** adds `users.token_version`, a whole number, not null, with a server default of 0 that fills the users already there. No table, grant or policy changes.
- **A token version in every token.** Each token carries `ver`, the user's token version when it was issued. A token without it, or whose `ver` is not a whole number, is refused, and `authenticate` refuses one whose version is not the user's: cookie and bearer token alike answer 401 `not_authenticated`, as a signed-out token does. Raising a user's version therefore ends every session of the account at once. Tokens from before `0010` carry none, so everyone signs in again once.
- **A sign-in's re-hash** of an out-of-date password hash is written only while the stored hash is still the one sign-in checked, so a sign-in racing a change of password can't put the old one back.
- **The takeover, in `core/identity`:** `add_user` takes the organisation lock and then adds the user as `create_user` does. With `replace_waiting`, an account with that email that is still waiting (no role) is taken over instead: the new password, the roles (each once, in the eight's order), the name given or none, the lockout cleared, able to sign in, and its token version raised, with `identity.user.replace` written (actor `system`; refs `user`, `roles`, `via`). An account with a role is never taken over (`email_taken`), and a takeover refused for a weak password or a long name changes nothing.
- **`fource-server create-user --replace-waiting`** is that takeover from the command line; no endpoint does it. `create-user`, with or without the flag, now holds the organisation lock, as ADR-0048's point 4 says it does and until now it did not.
- **A database migrated only to `0009`** answers `setup_incomplete` to sign-in, sign-up, setting up the first account and every signed-in call, and the account commands say it isn't set up.
- Two older tests follow from the new column. The sign-up switch's test of a database without the settings table can no longer make its accounts on one at `0008`, so it drops the table from a migrated one; its assertions are the same. A test that said a token outlives an upgrade is renamed, and it and the comment on `signed_in` say what now holds.

## Why

Nothing checks that a sign-up's email belongs to whoever typed it, so someone can sign up under a colleague's address. The server's operator needs to hand that waiting account to the right person, and whoever signed it up must be out of it at once. On 2026-12-25 the owner approved how ([ADR-0048](../../../adr/0048-managing-accounts.md), point 11): sessions end by a token version, where the plan had a cut-off time per user; the re-hash is written only while the stored hash is the one checked; the name is the one given or none; and the account is made able to sign in.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/migrations/versions/0010_add_users_token_version.py` | each user's token version |
| `core/identity/src/fource/identity/models.py`, `tokens.py`, `service.py` | `ver` in every token, a different or missing one refused; the guarded re-hash |
| `core/identity/src/fource/identity/accounts.py`, `__init__.py`, `core/identity/README.md` | `add_user` |
| `core/ledger/src/fource/ledger/chain.py` | the entry type `identity.user.replace` |
| `apps/server/src/fource/server/cli.py`, `deps.py`, `apps/server/README.md` | `create-user --replace-waiting`; `signed_in`'s comment |
| `core/identity/tests/test_takeover.py`, `test_tokens.py`, `test_service.py` | the version, the re-hash and the takeover |
| `apps/server/tests/test_takeover.py`, `test_takeover_postgres.py`, `test_cli.py`, `test_migrate.py`, `test_settings.py`, `test_api.py`, `test_guard.py` | old tokens, a database at `0009`, the command, the migration, and on PostgreSQL the lock and a racing sign-in |
| `docs/architecture/` (`api`, `identity`, `database`, `ledger`, `overview`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, or, where the code was already there, against that code broken on purpose, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`) unless PostgreSQL is named:

- Migration `0010`: its test failed before the migration (no such column), and `test_migrate.py` passed with it.
- The version in the token: 10 tests failed before the code; with it, the `core/identity` and server tests gave 357 passed. With the version comparison taken out of `authenticate`, 1 failed; with `ver` no longer required or type-checked, 5 failed.
- Old tokens on the server, by cookie and by bearer: the tests passed as written, and 1 failed with the comparison taken out, and again with `ver` not required.
- A database at `0009`: the tests passed as written, and 2 failed with `column_missing` no longer recognising SQLite's words.
- The re-hash: its test failed before the guard, and again with the hash condition taken out of it.
- The takeover: its tests stopped at their import before `add_user` existed; with it, the identity and ledger tests gave 263 passed. Without the version raised, the role checked, the lockout cleared, the account made active or the name replaced, 1 test failed each time.
- The command: 3 tests failed before the flag existed; with it, `test_cli.py` and the smoke tests gave 80 passed. With the flag not passed on, 2 failed.
- On PostgreSQL: the two lock tests passed, and both failed with `lock_org` taken out of `add_user`. The racing sign-in passed, and failed with the old unguarded re-hash: the old password came back.

A review before pushing read every changed line and confirmed three findings, none of them a bug in what the branch does:

- One test's check that a takeover resets the count of wrong passwords could never fail, as the lockout it set up first had already reset it. A new test stops one guess short of the lock (`871035df`): it passed as written, and failed with the reset taken out (a count of 4, not 0), while the older test still passed.
- The branch did not land on the branches below. Branch 10's review fixes had changed the line in `cli.py` next to the identity import this branch rewrites. Branch 11 took those fixes by a merge (`dcc4bcc4`), this branch was rebased onto it, and the one conflict, those two import lines, keeps both changes.
- The branch's size, which is not changed (below).

Then `just check` at `871035df`, one recipe at a time, on Windows 11:

- `lint`: 308 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `licences` and `secrets` pass.
- `test`: 974 passed, 110 deselected; the deselected ones are the 57 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `docs` failed only on this entry's own uncommitted draft ("not reachable from docs/README.md"), which its row in the log index mends. It is run again on the committed entry (below).
- `pytest -m postgres`, what `just test-postgres` runs, at `871035df`: 57 passed, against a local PostgreSQL 18. This run includes `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, the jobs test that failed once in branch 11's run.
- `web-e2e`: 101 passed in 1.8 min (49 desktop, 49 tablet, 3 server), once the web packages were linked into this worktree; the first try, without them, failed at once.
- `web-lint` and `web-test` were not run in this worktree, where ESLint follows the linked `node_modules` and hangs. They ran once for this stack, in the main checkout at `0d542b27`; this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land: all thirteen branches merge in order on `4ce-core` with no conflict (simulated with `git merge-tree`).

The commit after `871035df` changes only docs: this entry, the state page and the log index. At the tip, `tools/docs_check.py --base dcc4bcc4`, the branch below, passes with the rules CI applies to a branch.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 11, the takeover, and gives `create-user` the organisation lock of point 4.
- **A version, not a cut-off time.** A token's issue time has whole seconds only, so a cut-off can't tell a fresh token from an older one of the same second, and a sign-in that read the old password just before the change would still get a token issued after it.
- **`ver` is required,** with no default in `issue_token` or in a token's payload, so no caller can leave it out; a token without one can't be told from one a takeover ended, so it is refused too.
- **Waiting means no role,** so an account whose roles an Admin took away can be taken over as well.
- **The account is kept, not remade:** it keeps its id, which its ledger entries name.
- **For an email nobody has, `--replace-waiting` creates the account,** as the command does without the flag.

## Docs updated

`docs/architecture/api.md` (`create-user`'s row; which tokens answer 401; migrating first), `identity.md` (a section on taking over a waiting account; the re-hash; the token's fields and version; creating users; sign-up's known limits; the `identity.user.replace` row), `database.md` (`0010`; what needs PostgreSQL), `ledger.md` (the entry type), `overview.md` (identity's row), `core/identity/README.md` (`add_user`, `issue_token`, `authenticate`, `sign_in`, the users table), `apps/server/README.md` (the command), `docs/state.md`, `docs/log/README.md` (this entry's row).

ADR-0048 is not changed here: its point 11 and its consequences already name migration `0010` with branch 2's review fixes, which land first. The `updated:` date on line 6 of `ledger.md` is left as it is: fixes on lower branches changed it, so changing it here too would conflict when the stack lands.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The branch is about 880 changed lines** before this entry, over twice the 400 or so AGENTS.md asks, and one commit, the takeover with its first tests (`49de39b4`), is 106 lines where it asks for under about 100. It is kept as one branch, as branch 11 was, because the token version, the guarded re-hash and the takeover only work together: without the version a takeover leaves its sessions open, and without the guard a racing sign-in can restore the old password.
- **After `just migrate` everyone signs in again once:** a call with an older token answers 401 `not_authenticated`, which the web app should meet with the sign-in screen, as it should in the open tabs of an account taken over. No request or response changes shape.
- The takeover is the command line's only; no endpoint does it.
- A database at `0009` is tested on SQLite only.
- A jobs test, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, fails now and then on PostgreSQL, though it passed in the run above: two workers racing for an hourly job can leave a second occurrence queued. It is outside WP-ID-02 and unchanged here.
- Still to come in this stack: the setup code on the console.
