---
title: "Pack system: the registry's reads"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-registry
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: the registry's reads

## What changed

`fource.packs` can now read what an organisation has installed, as the web app's pack screens will show it. No route calls these reads yet.

- **`list_packs(session)`** gives one `PackSummary` for each installed pack, by id: what its active version says, or the newest installed when none is active, by version number. It has the namespaced subject and role ids with labels in the pack's first locale, the signatures the `signatures` column holds, and what is known of the version's tests. `verified` is always false.
- **`pack_detail(session, pack_id)`** adds the locales, the minimum profile, the hash, each rule pack with its rules and the clauses they name, and every installed version, newest first, with the ledger entry that installed it. A pack the organisation doesn't have raises `PackNotFound` (404 `pack_not_found`).
- **Neither read loads a file's bytes.** File paths are read, and only for a version that names a `calculators`, `documents` or `workflows` folder.

The [pack system](../../../architecture/packs.md#the-registry) says the same field by field.

## Why

WP-PK-02, the pack loader, tenth branch, stacked on [`wp/WP-PK-02-install-command`](2027-01-02-wp-wp-pk-02-install-command.md) (`f53a254c`).

It builds the reads behind D14 of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 12), the read-only list and detail for the web screens, with the namespaced ids of D5. Following D8 and D2, `tests.state` is `none`, `not_run` or `passed`, and a kind's folder is whatever `contents` names. Two of the owner's answers of 2026-12-27 show in what is read: a pack with content that has no test runner can't activate (3), and activation refuses every pack until signatures can be checked (2), so nothing is reported as verified.

Where the build differs from the plan, or goes beyond it:

- **Three test commits and three feature commits,** not one and two, to keep them small. Some still run a little over 100 lines (up to 122).
- **A label with nothing in the pack's first locale** is given as the first label written. The design does not cover this case.
- **`tests.total` counts the rule packs' tests only,** since no other kind has a test format yet.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/registry.py` | `list_packs`, `pack_detail` and what they return |
| `core/packs/src/fource/packs/errors.py` | `PackNotFound` |
| `core/packs/src/fource/packs/__init__.py` | the new names |
| `core/packs/tests/test_registry.py` | new: 17 cases |
| `core/packs/README.md` | the new names, and what the package does now |
| `docs/architecture/packs.md` | the registry |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building, each time with `uv run pytest core/packs/tests/test_registry.py`:

| Test commits | Before the code | With it |
| --- | --- | --- |
| `7d5bbc2c`, `4c9abdee` (the list) | the file failed to collect: `cannot import name 'PackSummary'` | 11 passed (`b7617cb5`) |
| `6a653e48` (one pack) | the file failed to collect: `cannot import name 'PackDetail'` | 16 passed (`eef053ab`) |

Broken on purpose, then restored:

| What was broken | What failed |
| --- | --- |
| the active version ignored | 2 tests |
| versions ordered as text | 2 tests |
| an active version not reported as passed | 1 test |
| a label ignoring the locale | 1 test |
| the file bytes selected | 5 tests, with the one that watches for them |

A review before pushing read all 624 changed lines and found one small gap: every test case named a kind's folder after the kind, so code that took the kind's name as the folder would have passed. A case with another folder name was added (`bb690e11`). It passed at once, as the code was right, and with the code changed to use the kind's name it alone failed (1 failed, 16 passed). The constant that holds the kinds was renamed to say so (`23e31162`).

**The full check and the PostgreSQL tests** first ran on `0a31cea958254a335733e30d70692a5e9265e8a0`, this branch's code before it was moved (below), on Windows 11. The recipes of `just check`, one at a time:

- `lint`: 453 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality` and `secrets` pass.
- `docs`: failed on one line only, `docs/state.md: last updated 8 days ago; update it at least weekly`.
- `licences`: 89 components checked, 222 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1784 passed, 127 deselected in 795 s.
- `web-e2e`: 101 passed.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server: 65 passed, 1846 deselected in 125 s, on the first run. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branches below gained docs commits after that check, so these commits were rebased onto `f53a254c`, with no conflicts. Between `0a31cea9` and the rebased tip, `23e31162`, only `docs/log/README.md`, `docs/state.md` and the entries of the two branches below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `23e31162`, `lint` (455 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass. The state page's date, brought up to date on a branch below, is why `docs` passes now.

**The stack, simulated with `git merge-tree` on both trunks** at `23e31162`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the nine earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 2104628f)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as c855d222), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `23e31162` adds only this entry and the log index's row. `tools/docs_check.py --base f53a254c` and `tools/repo_check.py --commits f53a254c..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 626 changed lines before this entry, without `uv.lock` (620 added, 6 removed: code 270, tests 319, docs 37), against the build plan's estimate of about 550.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: followed, unchanged, still **proposed**.
- **The owner's answers of 2026-12-27** carried out here: signatures (2) and tests (3), as above.
- No ledger type or ref is added: reads write no entry.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/packs.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row). The routes' page and the state page are left to the next branch, which is when something can be read from outside.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing outside the package reads the registry yet.** The routes come with the next branch, `wp/WP-PK-02-registry-routes`.
- **The reads are tested on SQLite only.** No test runs them on PostgreSQL.
- **`list_packs` reads every installed version's row,** manifest and rule packs included, to show one line per pack.
- **Without `PYTHONUTF8=1` on Windows,** `tools/docs_check.py --base` reports accepted ADRs as edited, although they are not, because it reads `git show` output in the system code page. Not changed here.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; upgrading an active pack waits for Phase 3; and a pack id is not tied to its author until WP-PK-03.
