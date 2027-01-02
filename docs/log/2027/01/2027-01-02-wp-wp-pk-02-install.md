---
title: "Pack system: installing a pack version"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-install
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, core/ledger, docs]
tags: [4ce, log, packs]
---

# Pack system: installing a pack version

## What changed

A loaded pack can now be stored as an installed version, by a call in the package. No command or route makes that call yet, so nobody can install a pack from outside.

- **`install_pack(session, pack, by=)`** stores the version's row, a row for each file with its bytes, and a `pack.install` ledger entry, all in the caller's transaction. `by` is the user who installs, or None for the server's operator, whose entry has the actor `system`.
- **The same content again** writes nothing. A copy with a signature block the version lacks adds that block and writes a second entry. A different block for a role that has one is refused (`pack_signature_conflict`, 409), and so is other content under an installed version (`pack_version_conflict`, 409).
- **Any pack that loads installs,** signed or not. No signature is verified.
- **Installs at once take turns:** the call takes the organisation's lock first.
- **A new ledger entry type, `pack.install`,** with six refs: `pack`, `pack_version`, `pack_sha256`, `files`, `author_key` and `approver_key`. A missing signature's key ref is an empty string.
- **A pack whose signature `key` a ref can't hold** (not printable text, or over 1000 characters) is now refused when it is checked. `fource.ledger` exports `MAX_REF_LENGTH` for this.

The [pack system](../../../architecture/packs.md#installing) and [ledger](../../../architecture/ledger.md) pages say the same.

## Why

WP-PK-02, the pack loader, eighth branch, stacked on [`wp/WP-PK-02-migration`](../../2026/12/2026-12-28-wp-wp-pk-02-migration.md) (`92e1ae93`).

It builds the install step of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 10): decisions D10 (a later copy may only add signatures) and the ledger entry of its "Ledger types" table. It carries out the owner's answers of 2026-12-27 on the ledger types (1) and on signatures (2), and the project lead's answer of 2027-01-02 on the key refs (below).

Where the build differs from the plan or goes beyond it:

- **The organisation's lock, not a savepoint.** The plan answered two installs at once by reading the unique constraint's error. That covers two inserts of a new version, not two copies adding different approver blocks, where the later one would overwrite the earlier. `install_pack` takes `lock_org` first, which covers both, so a caller calls it first in its session.
- **`Installed.added`** says whose signature was added, for the command that comes next.
- **The signature-key check** was not planned: the schema allows any string there, and the ledger append would have failed on one a ref can't hold.
- **An empty key ref.** The approved table gives the six refs with a key ref null when its signature is absent, and a ref can't hold a null. The first build left that ref out. A review before pushing found that this departs from the approved names, so every entry now has all six, with an empty string for a missing key. The project lead confirmed the empty value on 2027-01-02.
- **`docs/state.md` changed too** (one sentence and its date), which the plan leaves to a later branch: the page was 8 days old, which the docs check refuses.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/install.py` | new: `install_pack`, `Installed`, the entry's refs |
| `core/packs/src/fource/packs/errors.py` | `PackVersionConflict`, `PackSignatureConflict` |
| `core/packs/src/fource/packs/validate.py` | a signature's `key` must fit a ledger ref |
| `core/packs/src/fource/packs/__init__.py` | the new names |
| `core/packs/tests/test_install.py` | new: 10 tests |
| `core/packs/tests/test_manifest.py` | the key that a ref can't hold |
| `core/packs/README.md` | the new names and what the package does now |
| `core/ledger/src/fource/ledger/chain.py` | `PACK_INSTALL`, and ADR-0019 among the docstring's sources |
| `core/ledger/src/fource/ledger/__init__.py`, `core/ledger/README.md` | `MAX_REF_LENGTH` exported |
| `docs/architecture/ledger.md` | the type, its refs and how a missing key is written |
| `docs/architecture/packs.md` | installing, the refusals, the lock |
| `docs/state.md` | what this branch adds; `updated:` |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building:

| Test commits | Before the code | With it |
| --- | --- | --- |
| `cb4eee4a`, `7dfa042d` (`test_install.py`) | `ImportError` at collection: no `Installed` or `install_pack` | 7 passed (`17cb4362`) |
| `85ce1020` (added signatures) | `ImportError`; with only the error class added for the run, 3 failed, 7 passed | 10 passed (`ea338257`) |
| `90c78e6b` (`test_manifest.py`) | 2 failed, 11 passed | all passed (`53d66852`) |
| `1e5e94b4` (all six refs) | 2 failed, 8 passed: `KeyError: 'approver_key'` | 10 passed (`aa4abf49`) |

Broken on purpose, each then restored:

- No organisation lock: `test_installs_at_once_take_turns` (a `UNIQUE` `IntegrityError`) and `test_two_approvers_at_once_do_not_overwrite_each_other` failed.
- No hash comparison: `test_the_same_version_with_other_content_is_refused` failed.
- No check of a differing block: `test_a_signature_is_never_replaced_or_taken_away` and the two-approvers test failed.
- `"none"` as the author key's default: `test_an_unsigned_pack_installs` failed.
- Both conflict codes renamed to `pack_conflict`: both conflict tests failed.

While building, before the review's fixes, a temporary test ran `install_pack` on PostgreSQL as the app role and passed, then was removed: two installs of a new version gave `new` and `none`, two different approvers gave one `signatures` and one `PackSignatureConflict`, a second organisation got `new`, and `verify_ledger` reported no problems.

A review before pushing read all of the branch's changed lines and found three things, all fixed: the key refs left out (`aa4abf49`, `2c3e6c51`), no test of the conflicts' codes and statuses (`9141765b`), and a doubled "and" in the ledger page's list of types (`895d78ce`). After the fixes, `uv run pytest core/packs core/ledger`: 302 passed.

**The full check,** on Windows 11, first ran at `895d78ce`. The recipes of `just check`, one at a time:

- `lint`: 450 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality` and `secrets` pass.
- `docs`: failed on one line only, `docs/state.md: last updated 8 days ago; update it at least weekly`.
- `licences`: 89 components checked, 220 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1759 passed, 127 deselected in 485 s.
- `web-e2e`: 100 passed, 1 failed: on the desktop project, `icons fit their buttons on /ui` timed out after 30 s waiting for the network to go idle. The whole of `web-e2e` run again: 101 passed.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server, at `895d78ce`: 1 failed, 64 passed, 1821 deselected in 54 s, the failure being `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, which fails now and then for a reason outside this work. Run again: 65 passed, 1821 deselected in 55 s. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Run again before this entry.** The branches below had not moved since that check (this branch was still at `895d78ce`), so its long steps were not repeated. At `895d78ce`, `lint`, `imports`, `repo-check`, `neutrality` and `secrets` pass, and `docs` failed on the same line. At `944d4a02`, which only changes the state page, `repo-check`, `neutrality`, `docs` and `secrets` pass.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the seven earlier pack branches and this one:

| Trunk | At `895d78ce` | At `944d4a02` |
| --- | --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 946240a7)` | `the whole stack lands in order (as 4c3d8860)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 94365642), with docs/log/README.md and docs/state.md merged line by line` | `the whole stack lands in order (as f01827df), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `944d4a02` adds only this entry and the log index's row. `tools/docs_check.py --base 92e1ae93` and `tools/repo_check.py --commits 92e1ae93..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 428 changed lines before this entry, without `uv.lock` (418 added, 10 removed: code 160, tests 224, docs 44), against the build plan's estimate of about 600.

## Decisions

- No ADR is added by this branch. ADR-0019, the pack spec, which the next branch of WP-PK-02 writes, is where `pack.*` entries are decided.
- **The owner approved the pack ledger types and their refs on 2026-12-27** (answer 1): `pack.install`, also written when a signature is added later, with `pack.activate` and `pack.retire` to follow. This branch adds `pack.install` alone.
- **Signatures** (answer 2 of 2026-12-27): any valid pack installs, signed or not, and a later copy can add signatures.
- **The key refs** (the project lead's answer of 2027-01-02): keep all six approved names and write an empty value for a missing signer's key.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/ledger.md`, `docs/state.md`, `core/packs/README.md`, `core/ledger/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing installs a pack from outside yet.** The command comes with the next branch. No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **No signature is verified until WP-PK-03.** The `signatures` column and the two key refs hold what the copies said.
- **No test in the repository installs on PostgreSQL;** the one run that did is described above.
- **A pack id is not tied to its author until WP-PK-03,** so another author's folder can take the same id. A higher version of it could be installed and, once activation exists and the first is retired, activated.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; and upgrading an active pack waits for Phase 3.
