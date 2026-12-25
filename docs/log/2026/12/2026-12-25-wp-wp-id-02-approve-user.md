---
title: "Accounts, part 1: approving from the command line"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-ID-02-approve-user
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [core/identity, apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: approving from the command line

## What changed

- **`fource-server approve-user EMAIL --role ROLE [--role …]`** (`apps/server`), and `just approve-user`, set the roles of the account with that email: approve a sign-up, or change anyone's ([ADR-0048](../../../adr/0048-managing-accounts.md), point 9). The email is matched as sign-in matches it. The command prints what the account now holds; an unknown email, a change that would leave no active Admin, or a database not yet migrated is one line and exit 1. A database it can't read for another reason is one line too, naming only the error's class.
- **`set_roles`** (`core/identity`) takes `by=None` for it: there is no acting Admin to read again, and the `config.change` entry's actor is `system`. The organisation lock and the last-Admin rule hold as for the people list's change.
- Without an acting Admin, the person's own active flag matters again: taking the role from a deactivated Admin leaves the active Admins as they were, so it is never `last_admin`, even when no Admin is active.
- `create-user`'s database handling becomes a helper both commands share (`_in_org`), and the line a command prints now comes once its session has committed. `core/identity` exports `user_by_email`.

## Why

WP-ID-02, part 1 (ADR-0048, point 9). The design the project lead approved on 2026-11-22 lets an Admin approve a sign-up from the people list or with `approve-user` on the server, and the point puts both through one function. The command needs no browser and no Admin account, so it also serves a server where no account can approve anyone yet. November's build had the command; this one follows it, with the ADR's entry type and refs.

## Files

| Path | Change |
| --- | --- |
| `core/identity/src/fource/identity/accounts.py`, `__init__.py`, `core/identity/README.md` | `set_roles` with no acting Admin; `user_by_email` exported |
| `core/identity/tests/test_roles.py` | the command line's changes: recorded as `system`, an Admin kept, a deactivated Admin's role free to go |
| `apps/server/src/fource/server/cli.py`, `justfile` | `approve-user`; `_in_org` |
| `apps/server/tests/test_cli.py` | what the command prints, changes and refuses |
| `apps/server/tests/test_postgres.py` | the command as the app role on PostgreSQL |
| `docs/architecture/` (`api`, `identity`, `repository`), `apps/server/README.md`, `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was run before the code that makes it pass, at each commit as pushed, with the selection `just test` makes (`-m "not postgres and not redis and not minio"`):

- The role change from the command line: at `139f8109`, the three new identity tests failed on `Forbidden`, as `set_roles` still read an acting Admin; at `c2a6a4af`, 12 passed.
- The command: at `0282c5b7`, the three new command-line tests failed, and the new PostgreSQL test with them, on `invalid choice: 'approve-user'`. At `f6fcf2bd`, which moves `create-user` onto the shared helper, the command-line and smoke tests other than those three gave 72 passed. At `73ff25e6`, the three passed, and so did the PostgreSQL test.
- Each piece was then broken in turn at run time, from a pytest plugin kept outside the repo, against the 86 tests of `test_roles.py` and `test_cli.py`, and every break was caught: `set_roles` reading an acting Admin even when there is none (5 tests failed); the entry's actor taken from `by` even when it is None (3); a deactivated Admin counted (1, the deactivated Admin's test, on `LastAdmin`); an unknown email not refused (1); the command printing the roles asked for rather than those kept (1). Unbroken, before and after, the 86 passed.
- On PostgreSQL: the command, run as the app role, gives a Viewer the role Author and refuses to take the only Admin's role. With the commands' helper opening a session outside the organisation, from a plugin kept outside the repo, it failed at its first `create-user`: row-level security refused the new row, which had no organisation. Unbroken, before and after, it passed.
- The stack as it would land: before this branch, branches 1 to 9 merged on `origin/4ce-core` in order with every review fix (`1c0af2cc`, built with `git merge-tree`) gave 926 passed, 103 deselected in `just test`, and 50 passed in `pytest -m postgres`.

Then `just check` at `daf54ab7`, one recipe at a time, on Windows 11:

- `lint`: 298 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 920 passed, 103 deselected in 217 s; the deselected ones are the 50 PostgreSQL tests, run apart (below), and the 53 Redis and MinIO tests, which did not run.
- `pytest -m postgres`, what `just test-postgres` runs, at `daf54ab7`: 50 passed, 973 deselected in 60 s against a local PostgreSQL 18.6, the version CI uses, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows. The Redis and MinIO tests have not run here; nothing they cover changed.
- `web-e2e`: 101 passed in 2.2 min (49 desktop, 49 tablet, 3 server), on the first run.
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files; 742 passed in 119 files, and the tools' 21 in 3. This branch changes nothing in `apps/web/` or `tools/`.

The commit that followed `daf54ab7` before the review changes only docs: this entry, the state page and the log index. At the tip, `lint`, `imports`, `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass again, and so does `tools/docs_check.py --base 14fe7a7b`, the branch below, with the rules CI applies to a branch.

After the review, two fixes:

- `be6bdc7c`: `create-user` and `approve-user` tell a database not migrated from one they can't read. Their shared helper caught only `OperationalError` and called every one not migrated, while on PostgreSQL a missing table or column is a `ProgrammingError`, which ended in a traceback. "Not set up yet" is now said only for a missing table or column, and any other such error names only its class. The 8 new cases failed first (8 failed, 74 deselected); with the fix, `test_cli.py` gave 82 passed.
- `73da6e91`: `just` passes a recipe's arguments on unquoted, so a two-word role needs a second pair of quotes, `--role "'Skill Approver'"`, now said in the `justfile` and the command table (`repository.md`). A dry run showed `--role "Skill Approver"` reaching the command as two words and the doubled quotes as one; run through PowerShell against an empty database, the first was refused by the argument check (`invalid choice: 'Skill'`) and the second passed it. The same commit has the identity page's role-change refusals name `not_found`, as the branch below now answers.

Then `just check` at `73da6e91`, one recipe at a time, on Windows 11:

- `lint`: 299 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 928 passed, 103 deselected in 184 s; the PostgreSQL, Redis and MinIO tests are deselected, and `pytest -m postgres` was not part of this run.
- `web-e2e`: 101 passed in 2.0 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run in this worktree; their run for this stack is the one above, at `0d542b27`.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds point 9's command-line way in.
- **No acting Admin from the command line.** Whoever can run commands on the server can already change its database; requiring an Admin there would only keep a server with no Admin from getting one. The entry's actor is `system`, as for `create-user`.
- **The active-flag condition is back in the last-Admin check.** Branch 9 left it out, as it could never matter there: a deactivated person is never the acting Admin, so the acting Admin is always another active one. With no acting Admin it can matter, so it returns, with a test.
- **The unknown email's message is the command's own,** "No account has that email.", as the command looks the account up by email, where `set_roles`'s own `UserNotFound` speaks of a person in the organisation.
- **At least one `--role`,** as `create-user` requires; taking every role away stays with the people list.
- **One helper for the commands' database handling** (`_in_org`), as November's build had, rather than a second copy of `create-user`'s; it prints once the session has committed.

## Docs updated

`docs/architecture/api.md` (the command table), `identity.md` (role changes from the command line, and a deactivated Admin's role; the `config.change` row's actor), `repository.md` (the recipe), `apps/server/README.md` (the recipe), `core/identity/README.md` (`set_roles`; `user_by_email`), `docs/state.md`, `docs/log/README.md` (this entry's row).

The `updated:` date on line 6 of `identity.md` is left as it is: fixes on branches 2 and 4 changed it, so changing it here too would conflict when the stack lands.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The command can't take every role away (it needs at least one `--role`); the people list can.
- Nothing can deactivate or reactivate an account yet, from the app or the command line: the approved plan's can-sign-in field waits, as ADR-0048 narrows the change to roles.
- Still to come in this stack: the Admin's sign-up switch, taking over a waiting account (`create-user --replace-waiting`) and the setup code on the console.
