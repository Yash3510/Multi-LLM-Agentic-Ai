---
title: "Pack system: a pack id with a NUL answers 404"
type: log
status: implemented
owner: R1
updated: 2027-01-03
date: 2027-01-03
branch: fix/WP-PK-02-nul-pack-id
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [apps/server, core/identity, core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: a pack id with a NUL answers 404

## What changed

- **A pack id holding a NUL is answered 404 `pack_not_found` on PostgreSQL too.** `GET` and `PATCH /api/packs/{id}` answered 500 `internal_error` there, and 404 on SQLite. `require_storable` in `core/packs`' `ids.py` answers before the query in `pack_detail`, `activate_pack` and `retire_pack`. Activating and retiring check the role first, as before.
- **Installing, activating and retiring are now tested on PostgreSQL,** as the app role. That path already behaved as on SQLite; no code changed for it.
- **Docs:** the [pack page](../../../architecture/packs.md) says how an id that can't be stored is answered, the `Forbidden` docstring says `role` can name several roles, the ledger page links each pack entry type to its own section, and [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md) cites a commit that is on a branch.

## Why

WP-PK-02, the pack loader, a fix stacked on [`wp/WP-RT-01-chat-adr`](2027-01-02-wp-wp-rt-01-chat-adr.md) (`a0f9de70`), which sits on the fifteenth pack branch (`4966eb60`). Published branches are not rewritten, so the fix goes on top. The plan is `pkfix-plan.md`, kept outside the repository and approved by the project lead on 2027-01-02.

It rests on checks of the open points the pack loader and chat ADR landings left, run on 2027-01-02 with temporary tests and guards that were removed afterwards. Their results are in `result.json`, and the files named here are kept beside it, outside the repository.

| Checked | What it showed |
| --- | --- |
| A NUL in the pack id (`verify-pg-1.log`, `verify-judge-2.log`, `judge-pg-pushed.json`) | on PostgreSQL as pushed, 500 for `GET` and for `PATCH` on and off; on SQLite 404. A temporary guard gave 404 (`verify-judge-3.log`: 1 passed; `judge-pg-fixed.json`) and kept `test_packs.py` and `core/packs` on SQLite at 265 passed |
| Install, activate and retire as the app role (`flow-sqlite.json`, `flow-postgres.json`) | all 29 steps the same on both engines. No PostgreSQL test ran any of them |
| The docs, by reading | the `Forbidden` docstring spoke of one role; the ledger page linked activating's entry to installing; ADR-0051 cited `1dac3f62`, which is on no branch |
| A damaged `manifest` or `signatures` column | 500 instead of a plain answer; needs direct database access. Not fixed here (below) |

**Two corrections to the [chat ADR's entry](2027-01-02-wp-wp-rt-01-chat-adr.md),** which is left as it is:

- It says the record's statements about the server name `1dac3f62`. That commit is on no branch; its code under `apps/` and `core/` is `7891e9f4`'s, and the record now names `4966eb60`, where the statements were checked again.
- Its 227 changed lines for the first review were counted against `1dac3f62`. Against `4966eb60` they are 225.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/ids.py` | `require_storable` |
| `core/packs/src/fource/packs/registry.py`, `activation.py` | call it before the pack's query |
| `apps/server/tests/test_postgres.py` | two tests and the fixture they share |
| `apps/server/tests/test_packs.py` | the SQLite case for the same 404 |
| `core/identity/src/fource/identity/errors.py` | the `Forbidden` docstring |
| `docs/architecture/packs.md`, `ledger.md`, `identity.md` | the sentence and the links; `identity.md` only its date |
| `docs/adr/0051-chats-and-runs-first-as-direct-answers.md`, `docs/adr/README.md` | the commit hash in two places; the index's date |
| `docs/log/README.md`, this entry | what changed |

## How it was built, reviewed and fixed

| Test commit | Before the code | With it |
| --- | --- | --- |
| `ceed3536` (the NUL id) | the PostgreSQL test failed (1) on `a0f9de70`'s code, `test_postgres.py:1527`: 500 `internal_error` where 404 `pack_not_found` was expected (`build-pg-1.log`). The SQLite case passed already (`test_packs.py`: 26 passed), as planned | 1 passed with `c108e78d` (`build-pg-2.log`) |
| `86089c8d` (install, activate, retire) | passed on its first run (`build-pg-4.log`: 1 passed), as it covers behaviour that already worked | nothing to add |

Broken on purpose, on PostgreSQL, then restored each time:

| What was broken | What caught it |
| --- | --- |
| all three `require_storable` calls removed (`build-pg-3.log`, `review-pg-1.log`) | the NUL test: 500 `internal_error` |
| only `retire_pack`'s removed (`review-pg-2.log`) | the NUL test, at its `PATCH` off |
| only `activate_pack`'s removed (`review-pg-3.log`) | the NUL test, at its `PATCH` on |
| the columns `_unaltered` compares cut to the first three (`build-pg-5.log`) | the install test, `test_postgres.py:1559`: 200 where 409 `pack_altered` was expected |

A review before pushing read all 121 lines as they then stood and found two small things. A test comment said no text column can hold a NUL, which is false on SQLite: reworded (`f9d4fb33`). The second was that the plan's four commits had become five, named below.

**Where the build differs from the plan.** Three commits more than its four before this entry:

- `bcfa224f`, the record index's date: the docs check asked for `docs/adr/README.md` once the docs commit was in, and commits are not amended.
- `f9d4fb33`, the review's comment.
- `8c46d325`, found while landing: the docs commit had moved the ledger page's `updated:` date, which the docs check doesn't ask for. A branch lower in the stack had already moved that line, so both stack simulations stopped there on a conflict (`stack-pkfix-code-old.log`, `stack-pkfix-code-new.log`). The date is back to the base's.

## How it was verified

On Windows 11, at `f9d4fb33`. The recipes of `just check`, one at a time (`fullcheck-pkfix.log`, and `fullcheck-pkfix-e2e.log` for the browser tests):

- `lint`: 469 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` exit 0.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1857 passed, 129 deselected in 736 s.
- `web-e2e`: 101 passed in 2.5 min, on its first run, the laptop on mains.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The whole PostgreSQL set, against a local server (`pg-pkfix.log`): 67 passed, 1919 deselected in 90 s, on its first run. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

`8c46d325` changes one date line in one page, so the tests above were not repeated after it. At `8c46d325`, `tools/repo_check.py --commits a0f9de70..HEAD` exits 0, and `tools/docs_check.py --base a0f9de70` reports only this entry as missing.

**The stack, simulated with `git merge-tree` on both trunks** at `8c46d325`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the fifteen pack branches, the chat ADR's and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 2a647463)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 84bdc144), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `8c46d325` adds only this entry and the log index's row. `tools/docs_check.py --base a0f9de70` and `tools/repo_check.py --commits a0f9de70..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 120 changed lines before this entry, without `uv.lock` (108 added, 12 removed: code 17, tests 89, docs 14), against the plan's estimate of about 240, which counts the entry.

## Decisions

- [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md), still **proposed:** only the commit it cites changed.
- **No new error code:** an id that can't be stored was never installed, so it is `pack_not_found`, as identity treats text that can't be stored.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/ledger.md`, `docs/architecture/identity.md`, `docs/adr/0051-chats-and-runs-first-as-direct-answers.md`, `docs/adr/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **A damaged `manifest` column** can still answer 500 after a retirement that was committed and written to the ledger, and **a `signatures` column that isn't a mapping** makes activating, listing and reading a pack answer 500. Both need direct database access. WP-PK-03 rewrites those reads, and WP-RL-01 decides whether columns are checked again after activation.
- **Left to chat step 1,** whose first branch merges the commits that rewrite these lines: the `approved()` docstring in `deps.py` and the identity page's line on `requires` don't name `requires_any`, and what the API page says of the route walk holds only once those commits are in.
- **ADR-0051 calls a refusal's `role` one core role,** where it can name several: for the sign-off step (WP-SO-01).
- **Dates left behind:** the ledger page says 2026-12-23 on this branch though its links changed here, and the API page's date, 2026-12-25, is older than its last change. The docs check asks for neither.
- **Run on Windows only.**
