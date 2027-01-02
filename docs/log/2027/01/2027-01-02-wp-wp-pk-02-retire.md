---
title: "Pack system: retiring a version and the active packs"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-retire
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, core/ledger, docs]
tags: [4ce, log, packs]
---

# Pack system: retiring a version and the active packs

## What changed

`core/packs` can now turn a pack off, and can list the packs that are on. No command or route calls either yet.

- **`retire_pack`** runs under the organisation's lock, reads the acting user again (an active Admin or Pack Approver) and turns off the pack's active version, clearing when and by whom it was activated. A pack with no active version writes nothing and gives the version installed last.
- **It is refused while another active pack depends on the pack** (`pack_needed_by`, 409), and writes nothing then. It does not compare the stored files, so a damaged version can still be turned off.
- **`pack.retire`,** a new ledger entry type, with the refs `pack`, `pack_version` and `pack_sha256`.
- **`active_packs`** gives the organisation's active packs by id, each with its version, hash, manifest, rule packs and namespaced subjects and roles. It reads no file.

The pack system page says the whole rule, under [retiring](../../../architecture/packs.md#retiring) and [the active packs](../../../architecture/packs.md#the-active-packs).

## Why

WP-PK-02, the pack loader, thirteenth branch, stacked on [`wp/WP-PK-02-activation`](2027-01-02-wp-wp-pk-02-activation.md) (`1d707d56`).

It builds the retiring part of decision D12 of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 16), and carries out the owner's answers of 2026-12-27: `pack.retire` and its refs (1), one active version at a time with upgrades left to Phase 3 (4), and who may act (5).

Where the build differs from the design or the plan, or goes beyond them:

- **Retiring clears `activated_at` and `activated_by`.** The ledger keeps who and when.
- **Any active pack that names this one in `depends` holds it on,** whatever range it asks for. The names are read from the `manifest` column, which activation matched against the files.
- **A pack with no active version answers with the one installed last,** not the highest number, so that a damaged `version` column cannot refuse a call that writes nothing (found in review, below).
- **One small move:** the namespacing of subject and role ids is now `ids.namespaced`, so that a loaded pack and an active pack share one rule.
- **`docs/state.md` is unchanged:** no command or route retires yet, and the build plan gives that update to the activation route's branch.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/activation.py` | `retire_pack` and the dependants check |
| `core/packs/src/fource/packs/registry.py` | `ActivePack` and `active_packs` |
| `core/packs/src/fource/packs/errors.py` | `PackNeededBy` |
| `core/packs/src/fource/packs/ids.py` | `namespaced` |
| `core/packs/src/fource/packs/validate.py` | uses `namespaced` |
| `core/packs/src/fource/packs/__init__.py` | exports the new names |
| `core/ledger/src/fource/ledger/chain.py` | `pack.retire` |
| `core/packs/tests/test_activation.py` | ten new cases |
| `core/packs/README.md` | the new names |
| `docs/architecture/packs.md` | retiring, the active packs, what is not built yet, a known limit |
| `docs/architecture/ledger.md` | the entry type and its refs |
| `docs/architecture/overview.md` | the `core/packs` row: activating and retiring are built |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building and fixing, on `core/packs/tests/test_activation.py` (SQLite):

| Test commit | Before the code | With it |
| --- | --- | --- |
| `bf442e7d` (retiring: its entry, refusals and guards) | `ImportError` at collection: no `PackNeededBy` | 43 passed (`90385dcf`) |
| `cc7232a4` (the active packs) | `ImportError` at collection: no `active_packs` | 44 passed (`7d03e020`) |
| `bdae3249` (retiring an inactive pack reads no version number) | failed with `PackAltered` | 45 passed (`f2911c40`) |

Broken on purpose, each caught, then restored:

| What was broken | Test that failed |
| --- | --- |
| the check for dependants dropped | `test_retiring_is_refused_while_an_active_pack_needs_it` |
| the stored files compared on retire | `test_a_pack_altered_since_it_was_activated_can_still_be_retired` |
| the active filter dropped from `active_packs` | `test_the_active_packs_are_listed_by_id_without_reading_a_file` |
| the order by id dropped from `active_packs` | the same test, once its packs were installed out of id order (`63d3163f`) |

A review before pushing read all 345 changed lines as they then stood and raised four points. The test of the active packs passed with their order by id removed: fixed (`63d3163f`). Retiring an inactive pack with a damaged `version` column was refused, in words about activating: fixed, test first (`bdae3249`, `f2911c40`). A known limit on the pack system page left out that another author's version also activates after a retire: fixed (`3e3df33d`). One test commit, `bf442e7d`, changes 146 lines, over the size guide; no commit was rewritten for it.

**The full check and the PostgreSQL tests** first ran on `14d4c8d387a78842039eeec3a7afdd0f5aa6919f`, this branch's code before it was moved (below), on Windows 11. The recipes of `just check`, one at a time:

- `lint`: 459 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1840 passed, 127 deselected in 988 s.
- `web-e2e`: 101 passed.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server, ran twice. The first run: 1 failed, 64 passed, 1902 deselected in 113 s, the failure being `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres` alone, which fails now and then for a reason outside this work. The second: 65 passed, 1902 deselected in 98 s. By the owner's go-ahead of 2026-12-27 the step counts as passed; the test's pending fix was not applied. These are the server's tests and none calls retiring or the active packs, so they show that nothing else broke, not that either works on PostgreSQL. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branches below gained docs commits after that check, so these commits were rebased onto `1d707d56`. Between `14d4c8d3` and the rebased tip, `3e3df33d`, only `docs/state.md`, `docs/log/README.md` and the entries of five branches below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `3e3df33d`, `lint` (464 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass.

**The stack, simulated with `git merge-tree` on both trunks** at `3e3df33d`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the twelve earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as e8447546)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as f2117052), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `3e3df33d` adds only this entry and the log index's row. `tools/docs_check.py --base 1d707d56` and `tools/repo_check.py --commits 1d707d56..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 368 changed lines before this entry, without `uv.lock` (345 added, 23 removed: code 129, tests 205, docs 34), against the build plan's estimate of about 450, which counts the entry.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: followed, unchanged, still **proposed**.
- **The ledger type and its refs:** the owner approved `pack.retire` and the three refs on 2026-12-27 (answer 1).
- **The owner's answers 4 and 5 of 2026-12-27:** one version is active at a time, and it changes by retiring it and activating another; an Admin or a Pack Approver may retire.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check and the PostgreSQL rerun (above).

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/ledger.md`, `docs/architecture/overview.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **No command or route retires yet,** and nothing reads the active packs. The route is a later branch of WP-PK-02; the domain model, guards per role, the run work, the rule engine and knowledge are to use the list.
- **Nothing compares the columns with the stored files after activation.** A later SQL edit to `manifest` or `rule_packs` would be given out by `active_packs`, and one that drops `depends` would let a needed pack be retired. The rule engine (WP-RL-01) should decide whether to check again.
- **A pack id is not tied to its author** until WP-PK-03, so another author's higher version of the same id installs, and activates once the first is retired.
- **Tested on SQLite only.** Neither retiring nor the active packs has been run on PostgreSQL.
- **Run on Windows only.**
