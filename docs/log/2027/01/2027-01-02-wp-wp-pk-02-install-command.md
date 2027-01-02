---
title: "Pack system: installing and listing packs from the command line"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-install-command
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [apps/server, core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: installing and listing packs from the command line

## What changed

A server's operator can now install a pack from a folder and list what is installed.

- **`fource-server packs install <folder>`** reads and checks the folder before any database is opened, then installs it in the organisation `FOURCE_ORG` as the system. It says whether it installed the version, found it already installed, or added a signature, and whose. A folder that is refused prints one line for each problem and exits 1.
- **`fource-server packs list`** prints one line for each installed version: id, version, `active` or `inactive`, and the first 12 characters of its hash, by pack id and then by version number. With none it prints `No pack is installed.`
- **`installed_versions(session)`** in `fource.packs` is the query behind the list.
- **ADR-0019, the pack spec,** is written whole and proposed.

The [pack system](../../../architecture/packs.md#from-the-command-line) and [running the server](../../../architecture/api.md#running-it) say the same. There is no install route.

## Why

WP-PK-02, the pack loader, ninth branch, stacked on [`wp/WP-PK-02-install`](2027-01-02-wp-wp-pk-02-install.md) (`99bc7c92`).

It builds two decisions of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 11): D10, installing from the command line, and D15, the one ADR. The ADR records the design and the owner's six answers of 2026-12-27.

Where the build differs from the plan:

- **The list query is in the package** (`core/packs/src/fource/packs/registry.py`), not in `cli.py`, so the server does not query the packs tables itself.
- **The first step's tests are two commits,** to keep each under about 100 lines.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/cli.py` | `packs install` and `packs list` |
| `apps/server/tests/test_cli.py` | 8 new cases |
| `core/packs/src/fource/packs/registry.py` | new: `installed_versions` |
| `core/packs/src/fource/packs/__init__.py` | the new name |
| `core/packs/README.md` | the new name, what the package does now, the ADR's link |
| `docs/adr/0019-pack-spec-namespacing-and-versioning.md`, `docs/adr/README.md` | new: ADR-0019 (proposed), and its row |
| `docs/architecture/api.md` | the two commands, and what they say before migration `0012` |
| `docs/architecture/packs.md` | installing from the command line |
| `docs/architecture/overview.md` | the `core/packs` row |
| `docs/state.md` | what this branch adds |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building:

| Test commits | Before the code | With it |
| --- | --- | --- |
| `2c6aecaf`, `2ac003cd` (`test_cli.py`) | all 8 new cases failed: argparse's `invalid choice: 'packs'` | all 8 passed (`c7bc4350`) |

Broken on purpose, then restored: loading the folder inside the database session failed the bad-folder test, and sorting versions as text failed the list test (2 failed, 6 passed; then 8 passed). Also as run while building, `uv run pytest apps/server/tests/test_cli.py` without the tests that need a service: 99 passed.

A review before pushing read all 299 changed lines and found no problems.

**The full check,** on Windows 11, ran at `e643277f`, this branch's code before it was moved (below). The recipes of `just check`, one at a time:

- `lint`: 452 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality` and `secrets` pass.
- `docs`: failed on one line only, `docs/state.md: last updated 8 days ago; update it at least weekly`.
- `licences`: 89 components checked, 221 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1767 passed, 127 deselected in 781 s.
- `web-e2e`: 101 passed.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

An earlier run on the same commit was stopped part way. Its `test` step had passed 1767 tests, and its `web-e2e` had 100 passed and 1 failed: `icons.spec.ts` on `/ui` timed out waiting for the network to go idle. The figures above are from the run after it.

The PostgreSQL tests, against a local server, at `e643277f`: 65 passed, 1829 deselected in 134 s, on the first run. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branch below gained two docs commits after that check, so these commits were rebased onto `99bc7c92`, with no conflicts. Between `e643277f` and the rebased tip, `488d8145`, only `docs/log/README.md`, `docs/state.md` and the entry of the branch below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `488d8145`, `lint` (453 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass.

**The stack, simulated with `git merge-tree` on both trunks** at `488d8145`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the eight earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as c6b84569)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as a4054339), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `488d8145` adds only this entry and the log index's row. `tools/docs_check.py --base 99bc7c92` and `tools/repo_check.py --commits 99bc7c92..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 299 changed lines before this entry, without `uv.lock` (287 added, 12 removed: code 75, tests 116, docs 108), against the build plan's estimate of about 600.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: added, **proposed**, to be accepted by R1.
- **The owner's answers of 2026-12-27** to the six questions of the design, recorded in the ADR: the three ledger types and their refs (1); any valid pack installs, signed or not (2); a pack with content that has no test runner can't activate (3); upgrades wait for Phase 3 (4); an Admin or a Pack Approver may activate and retire (5); ADR-0019 is written in WP-PK-02, JSON Schema is the only schema validation, and pack files are stored in PostgreSQL (6).
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/api.md`, `docs/architecture/overview.md`, `docs/adr/0019-pack-spec-namespacing-and-versioning.md`, `docs/adr/README.md`, `docs/state.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The commands are tested on SQLite only.** No test runs them on PostgreSQL.
- **Nothing activates a pack yet,** and no route reads the installed ones. Both come with later branches of WP-PK-02.
- **Without `PYTHONUTF8=1` on Windows,** `tools/docs_check.py --base` reports the accepted ADR-0024 and ADR-0049 as edited, although neither is, because it reads `git show` output in the system code page. Not changed here.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; upgrading an active pack waits for Phase 3; and a pack id is not tied to its author until WP-PK-03.
