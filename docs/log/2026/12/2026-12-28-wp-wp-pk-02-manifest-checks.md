---
title: "Pack system: the manifest checks and version ranges"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-PK-02-manifest-checks
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, tools, docs]
tags: [4ce, log, packs]
---

# Pack system: the manifest checks and version ranges

## What changed

`fource.packs` now refuses what a `pack.yaml` can say and the pack schema can't rule out, reads version ranges, and the repo check reads a `pack.yaml` as the loader does. No route, command or table changes, and nothing installs a pack.

- **The manifest checks** run inside `manifest_problems`, once the schema passes, so `load_pack` and the repo check both make them: `code` is empty; each `core_role` is a role of `fource.identity.Role`; no subject or role id is used twice; each dependency's `version` is a range and no pack depends on itself; `id` is at most 64 characters and `version` at most 32; and no two kinds in `contents` name the same folder.
- **Versions and ranges:** `Version` (three numbers, ordered), `parse_range` and `Range.accepts`. Only a space separates the comparators of a range.
- **The repo check** reads each `packs/<kind>/<id>/pack.yaml` with `load_data` and `manifest_problems`, so anchors and aliases, an unknown core role and a file that isn't UTF-8 are problems there too. It keeps its rule that `id` and `kind` match the folders.
- **`FORMATS` is no longer exported:** the repo check was its one user outside the package.

The [pack system](../../../architecture/packs.md#what-the-schema-cant-say) page says what is checked and what is not yet.

No migration, no ledger type, no setting and no new dependency.

## Why

WP-PK-02, the pack loader, fourth branch, stacked on [`wp/WP-PK-02-schemas`](2026-12-28-wp-wp-pk-02-schemas.md) (`83e96952`).

It builds step 2 of decision D4 (what the schemas can't check in the manifest) and D11 (versions and ranges) in the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`), with the part of D3 that has the repo check use the loader's reader. The repo check never passing a manifest the loader refuses is what this branch is for.

Where it differs from the build plan or goes further:

- **A valid unquoted `signed_at` passes the repo check.** Section 6, step 5 of the plan and the design's Tests line list an unquoted `signed_at` among the manifests the repo check refuses. It doesn't: D3 keeps timestamps as text, the loader takes such a manifest, and the repo check does as the loader does. A test holds that it passes; a `signed_at` that is not a time is still a problem.
- **A `pack.yaml` that isn't UTF-8 is a problem in the repo check.** It was skipped before as a binary file, so the repo check now hands over bytes.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/versions.py` | new: `Version`, `Range`, `parse_range` |
| `core/packs/src/fource/packs/validate.py` | `manifest_problems` makes the checks beyond the schema |
| `core/packs/src/fource/packs/__init__.py` | exports the three; `FORMATS` no longer |
| `core/packs/tests/test_versions.py`, `test_manifest.py` | new tests |
| `tools/repo_check.py` | `check_packs` takes bytes and reads and checks them as the loader does |
| `tools/tests/test_repo_check.py` | four new tests; passes bytes |
| `tools/tests/test_scaffold.py` | passes bytes |
| `core/packs/README.md` | the new API |
| `docs/architecture/packs.md` | the manifest checks, versions and ranges, the repo check |
| `docs/architecture/repository.md` | what the repo check does with a `pack.yaml` |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were run again on a copy of each of these commits before the push, with pytest: `core/packs/tests`, and for the repo check `tools/tests/test_repo_check.py` with `test_scaffold.py`.

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| Versions and ranges (`09bd0b67`; `3391461d`) | collection failed: `ImportError`, no `Version` | 126 passed |
| The manifest checks (`4e133104`; `267d6b1c`) | 9 failed, 127 passed | 136 passed |
| A wrong type stays the schema's problem (`0256e850`) | a test only: 137 passed on the code as it was | |
| The repo check reads as the loader does (`ca1da8cd`; `2791412b`) | 4 failed, 46 passed | 50 passed |
| Only a space separates comparators (`2793e3a3`; `104358a5`) | 4 failed, 138 passed | 142 passed |

Broken on purpose, on a copy of `b7126b41`, each then restored:

- `all` changed to `any` in `Range.accepts`: the two `>=0.2 <1.0` cases failed.
- The empty parts between repeated spaces kept: the case with repeated spaces failed.
- The later checks run whatever the schema said: `test_a_wrong_type_is_left_to_the_schema` failed.
- `>` changed to `>=` in the length check: `test_the_longest_names_and_an_empty_code_list_pass` failed.
- The repo check reading decoded text again: `test_a_manifest_that_is_not_utf_8_is_a_problem` failed.

A review before pushing read the branch as it was at `c32e68ed`, ran the tests of `core/packs` and `tools` (264 passed), pyright on both, the import contracts, ruff, the neutrality check and the repo check, and found no bug and three small points: a link in the page went to the wrong section (`b7126b41`); a tab, a line break or a no-break space separated comparators (`2793e3a3`, `104358a5`); and the unquoted `signed_at` above, which this entry records.

Then, on Windows 11, the recipes of `just check`, one at a time, at `b7126b41`:

- `lint`: 440 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 214 files scanned, 6 bundled services checked.
- `test`: 1722 passed, 125 deselected in 387 s.
- `web-e2e`: 101 passed in 1.7 min.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- The PostgreSQL tests were not run: this branch changes no database code. Nor were the Redis and MinIO tests: it changes no Redis or file-store code.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, `wp/WP-PK-02-data`, `wp/WP-PK-02-reader`, `wp/WP-PK-02-schemas` and this one, at `b7126b41`:

- on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as fd7d6078)`.
- on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as 6884a620), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `b7126b41` adds only this entry and the log index's row. `tools/docs_check.py --base 83e96952` and `tools/repo_check.py --commits 83e96952..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 361 changed lines before this entry, without `uv.lock` (320 added, 41 removed: code 156, tests 163, docs 42), against the build plan's estimate of about 600.

## Decisions

- No ADR is added or followed by this branch. The manifest checks and the form of a version range will be recorded in ADR-0019, the pack spec, which a later branch of WP-PK-02 writes.
- The owner's answer 6 of 2026-12-27 holds: JSON Schema is the only schema validation; what it can't say is checked in code, with no second model of the manifest.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

Licences: no dependency is added.

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/repository.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing calls `load_pack` yet.** No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **The checks beyond the schema wait for the schema to pass,** so an author with both kinds of mistake sees the schema's first.
- **The checks across files are the next branch's:** rule packs against one another and against the manifest, the folder's name in the loader, the other data files and namespacing.
- **Only a folder named `rules/` is searched for rule packs,** until that branch follows `contents`.
- **The repo check reads only `pack.yaml`,** and applies none of the loader's rules for the folder and its files.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; upgrading an active pack waits for Phase 3; and a pack id is not tied to its author until WP-PK-03, so another author's higher version of the same id could be installed and, once the first is retired, activated.
