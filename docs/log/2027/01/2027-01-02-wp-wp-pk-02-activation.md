---
title: "Pack system: activating a version"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-activation
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, core/ledger, docs]
tags: [4ce, log, packs]
---

# Pack system: activating a version

## What changed

`core/packs` can now turn on an installed version of a pack. No command or route calls it yet, and until pack signing is built (WP-PK-03) the verifier it ships with refuses every pack.

- **`activate_pack`** runs under the organisation's lock, reads the acting user again (an active Admin or Pack Approver) and turns on the version named, or the newest installed. The active version again writes nothing, and one version of a pack is active at a time.
- **Five checks, in order,** each refusing with its own 409 and writing nothing: the stored files still say what was installed (`pack_altered`); every rule pack names an approver; the version has both signatures and the verifier accepts them; every tested kind has a runner and every test passes; and each dependency is active at a version in its range.
- **`pack.activate`,** a new ledger entry type, with the refs `pack`, `pack_version`, `pack_sha256`, `author_key`, `approver_key` and `tests`.
- **Two seams for work not built yet,** both failing closed: a signature verifier (the one shipped refuses every pack) and a test runner for each tested kind (none is shipped).

The [pack system page](../../../architecture/packs.md#activating) gives the whole rule.

## Why

WP-PK-02, the pack loader, twelfth branch, stacked on [`wp/WP-PK-02-registry-routes`](2027-01-02-wp-wp-pk-02-registry-routes.md) (`18bc2a32`).

It builds decisions D7, D8 and the activation part of D12 of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 15), and carries out the owner's answers 1 to 5 of 2026-12-27.

**Two changes that the pack signing design (WP-PK-03) asked for:**

- The verifier is async and is given the activation's own session, inside its transaction and after the lock, so that the trusted keys can be read there.
- Activation compares the version's columns with its stored files, refuses a difference as `pack_altered`, and every later check acts on the copy parsed from the files.

Where the build differs from the plan, or goes beyond it:

- **More columns are compared:** `pack_id`, `version`, `kind` and `risk_tier` besides `manifest` and `rule_packs`. The server may update them too, and the dependency check and the ledger entry rely on them.
- **A runner that gives no result** is refused as `pack_tests_cannot_run`: a test that couldn't run never counts as a pass.
- **A `version` column that is not a version** is refused as `pack_altered`, where it first raised `ValueError` (found in review, below).
- **Test and code commits go by group of checks** (who may activate which version, with the signatures; the stored files; rules, tests and dependencies), not one test commit and then three code commits. Six commits run over 100 changed lines: `709fc220` (172), `09ac1377` (126), `05b84f1b` (127), `ba0d966b` (121), `1513ba61` (119) and `6c6e0bc0` (114).
- **Not split:** the plan suggests splitting past 700 changed lines, after the stored version is read with check 1. This branch was not split (size below).
- **Two small moves** so that activation and the registry share one rule each: which kinds need a runner is now `kinds_to_test` in `checks.py`, and `reading.py`'s folder reader is public as `contents_folders`.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/activation.py` | new: `activate_pack`, `read_stored`, `Changed`, `MAY_ACTIVATE` and the checks |
| `core/packs/src/fource/packs/checks.py` | new: the verifier and runner seams, `StoredPack`, `PackChecks` |
| `core/packs/src/fource/packs/errors.py` | eight refusals |
| `core/packs/src/fource/packs/__init__.py` | exports them |
| `core/packs/src/fource/packs/hashing.py` | `canonical_json`, used by the hash and the column comparison |
| `core/packs/src/fource/packs/reading.py` | `contents_folders` is public |
| `core/packs/src/fource/packs/registry.py` | uses `kinds_to_test` |
| `core/ledger/src/fource/ledger/chain.py` | `pack.activate` |
| `core/packs/tests/test_activation.py` | new: 35 cases |
| `core/packs/tests/fixtures/fake_checks.py` | new: a stand-in verifier and runner |
| `core/packs/tests/test_registry.py` | one docstring |
| `core/packs/README.md` | the new names |
| `docs/architecture/packs.md` | activating, the seams, what is not built yet |
| `docs/architecture/ledger.md` | the entry type and its refs |
| `docs/state.md` | a version can be activated in `core/packs` |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building, on `core/packs/tests/test_activation.py` (SQLite):

| Test commits | Before the code | With it |
| --- | --- | --- |
| `709fc220`, `0d62234c` (the ledger entry, signatures, who and which version) | `ImportError` at collection: no `Changed` | 11 passed (`05b84f1b`) |
| `ba0d966b` (stored files and columns) | 12 failed, 12 passed | 24 passed (`224e1827`) |
| `09ac1377` (approved rules, tests, dependencies) | 9 failed, 24 passed | 33 passed (`6c6e0bc0`) |
| `4c132ba2` (a version column that is no version) | 2 failed, 33 passed | 35 passed (`8a1204b3`) |

Broken on purpose while building, each caught by `test_activation.py`, then restored:

| What was broken | Tests failed |
| --- | --- |
| the columns not compared | 6 |
| the stored hash not compared | 1 |
| the columns compared with `==`, not as canonical JSON | 1 |
| rule approvals not asked | 1 |
| a missing runner skipped | 4 |
| an empty runner result passing | 1 |
| the dependency range ignored | 1 |
| an inactive user allowed to act | 1 |
| the signature blocks not required | 1 |

A review before pushing read all 1,000 changed lines as they then stood, found no bug that let a pack activate and raised three small points. A `version` column edited to text that is no version made activation crash instead of refusing: fixed, test first (`4c132ba2`, `8a1204b3`). Two lines of documentation still said activation was to come: fixed (`7faea3eb`). Six commits are over the size guide, named above; no commit was rewritten for it.

**The full check and the PostgreSQL tests** first ran on `7f23b8f84b06d4679efd3860e567f39db87022f4`, this branch's code before it was moved (below), on Windows 11. The recipes of `just check`, one at a time:

- `lint`: 459 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1830 passed, 127 deselected in 989 s.
- `web-e2e`: 101 passed.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server, passed on their first run: 65 passed, 1892 deselected in 148 s. They are the server's tests and none calls activation, so they show that nothing else broke, not that activation works on PostgreSQL. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branches below gained docs commits after that check, so these commits were rebased onto `18bc2a32`. Between `7f23b8f8` and the rebased tip, `7faea3eb`, only `docs/state.md`, `docs/log/README.md` and the entries of four branches below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `7faea3eb`, `lint` (463 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass.

**The stack, simulated with `git merge-tree` on both trunks** at `7faea3eb`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the eleven earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 2985b510)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 4a62e525), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `7faea3eb` adds only this entry and the log index's row. `tools/docs_check.py --base 18bc2a32` and `tools/repo_check.py --commits 18bc2a32..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 1,042 changed lines before this entry, without `uv.lock` (1,015 added, 27 removed: code 465, tests 507, docs 70), against the build plan's estimate of about 730, which counts the entry.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: followed, unchanged, still **proposed**.
- **The ledger type and its refs:** the owner approved `pack.activate` and the six refs on 2026-12-27 (answer 1).
- **The owner's answers 2 to 5 of 2026-12-27:** activation refuses every pack until signatures can be checked; content whose tests nothing can run cannot activate; one version is active at a time and upgrades wait for Phase 3; an Admin or a Pack Approver may activate.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/ledger.md`, `core/packs/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **No command or route activates yet,** and a pack cannot be retired. Both are later branches of WP-PK-02.
- **No pack activates on a real server** before signatures can be checked (WP-PK-03), and none with tested content before its runner: rules (WP-RL-01), calculators (WP-CA-01), documents (WP-RD-01), workflows (WP-RT-03). Test results are not stored.
- **A pack id is not tied to its author** until WP-PK-03, so another author's higher version of the same id installs, and activates once the first is retired.
- **Activation is tested on SQLite only.** The column comparison has not been run against what PostgreSQL gives back for its JSON columns.
- **Not verified, from reading only:** the registry also reads the `version` column, so a damaged value would likely make the pack list and detail answer 500; and a `signatures` column edited to something that is not a mapping would likely crash activation instead of refusing it. Neither would activate anything.
- **`MAY_ACTIVATE` is written twice,** here and in the server's pack routes. The activation route should use this one.
- **Run on Windows only.**
