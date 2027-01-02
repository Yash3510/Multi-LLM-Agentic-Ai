---
title: "Pack system: a guard for any of several roles"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-any-role
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, packs]
---

# Pack system: a guard for any of several roles

## What changed

The server's guard can now let in any one of several roles. No route takes it yet.

- **`requires_any(*roles)`** sits in `deps.py` beside `requires(role)`, which is unchanged. It builds on the same approved-account check, so a waiting account still gets `approval_pending`, and it reads the person's roles on that request.
- **An account with none of the roles** gets 403 `forbidden`: the message is `This needs the Admin or Pack Approver role.` and `role` is `Admin, Pack Approver`.
- **The contract's description of `role`** changed from "the role the request needs" to "the role, or roles, that may make the request", because `role` now holds every role that would do.

The API page says the whole rule, under [roles and the guard](../../../architecture/api.md#roles-and-the-guard).

## Why

WP-PK-02, the pack loader, fourteenth branch, stacked on [`wp/WP-PK-02-retire`](2027-01-02-wp-wp-pk-02-retire.md) (`9a531eb7`).

Activating and retiring a pack are for an Admin or a Pack Approver, and `requires` takes one role only. This branch carries out the owner's answer 5 of 2026-12-27, who may act, as decision D12 of the WP-PK-02 design describes it (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 17). The route that uses the guard is the next branch.

Where the build goes beyond the plan:

- **`errors.py` changed too,** for the description above. The change sits in the `docs:` commit, `30edce2b`, where the plan names only the API page for that commit.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/deps.py` | `requires_any` |
| `apps/server/src/fource/server/errors.py` | the contract's description of `ErrorBody.role` |
| `apps/server/tests/test_guard.py` | a test route for two roles, and one new test |
| `docs/architecture/api.md` | the guard for several roles, and what its 403 names |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building, on `apps/server/tests/test_guard.py`:

| Test commit | Before the code | With it |
| --- | --- | --- |
| `9382eb0b` (a route open to either of two roles) | `ImportError` at collection: no `requires_any` | 7 passed, 1 of them new (`9fff3dac`) |

Broken on purpose, each caught, then restored:

| What was broken | What failed |
| --- | --- |
| any one role turned into all of them | 1 failed, 6 passed: the Admin got 403 |
| only the first role checked | the new test (1 failed, 6 passed) |
| the guard built on the signed-in check, not the approved one | the two tests that walk the routes (2 failed, 5 passed) |

A review before pushing read all 68 changed lines and found nothing important. Its one nit is the `errors.py` change inside the `docs:` commit, recorded above; no commit was rewritten for it.

**The full check and the PostgreSQL tests** first ran on `eee3f42415fe36b5700646750880cc3b85695b0b`, this branch's code before it was moved (below), on Windows 11. The recipes of `just check`, one at a time:

- `lint`: 459 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1841 passed, 127 deselected in 989 s.
- `web-e2e`: 101 passed, first run.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server, ran once: 65 passed, 1903 deselected in 141 s. None of them calls the new guard, so they show that nothing else broke. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branches below gained their work-log entries after that check, so these commits were rebased onto `9a531eb7`. Between `eee3f424` and the rebased tip, `30edce2b`, only `docs/state.md`, `docs/log/README.md` and the entries of six branches below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `30edce2b`, `lint` (465 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass.

**The stack, simulated with `git merge-tree` on both trunks** at `30edce2b`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the thirteen earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 37ce89a8)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 3fa0624c), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `30edce2b` adds only this entry and the log index's row. `tools/docs_check.py --base 9a531eb7` and `tools/repo_check.py --commits 9a531eb7..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 68 changed lines before this entry, without `uv.lock` (61 added, 7 removed: code 16, tests 45, docs 7), against the build plan's estimate of about 250, which counts the entry.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: unchanged, still **proposed**.
- **The owner's answer 5 of 2026-12-27:** an Admin or a Pack Approver may activate and retire packs, through a `requires_any` guard beside `requires`. Answers 2 to 4 of that day shape activating and retiring themselves, built in the two branches below; this branch changes neither.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/api.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **No route takes the guard yet.** The activation route, the next branch of WP-PK-02, is to use it and to change the API page's sentence that says none does.
- **The docstring of `Forbidden`** (`core/identity/src/fource/identity/errors.py`) still says the answer names the role, in the singular. It was left, to keep `core/identity` and its page out of this branch.
- **No pack activates on a real server yet,** whoever asks: signatures can't be checked until WP-PK-03.
- **Web:** nothing to connect from this branch. Activating and retiring reach the screens after the route, in `wp/WP-UI-13-activation-on-server`.
- **Run on Windows only.**
