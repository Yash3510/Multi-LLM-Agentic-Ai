---
title: "Pack system: checking a pack against the published schemas"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-PK-02-schemas
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, tools, docs]
tags: [4ce, log, packs]
---

# Pack system: checking a pack against the published schemas

## What changed

`fource.packs` can load a pack folder and check it against the two published schemas. Nothing calls it yet: no route, command or table changes, and nothing installs a pack.

- **`load_pack(root, caps)`** reads the folder, checks what `pack.yaml` says against the pack schema and each `.yaml`, `.yml` and `.json` file under `rules/` against the rule pack schema, and gives a `LoadedPack`: the manifest, the rule packs, the files and the pack hash.
- **Every problem is listed,** each with its file and place, in one `PackInvalid` (`pack_invalid`, 422). For a mistake inside a rule, the problems are those of the shape the rule's `type` names.
- **`date-time` is checked.** The check moved from the repo check into `fource.packs` as `FORMATS`, and the repo check imports it.
- **In a schema `pattern`, `$` is the end of the text.** Python's own also matches before a last line break, so an id, a version or a locale ending in one passed.
- **Two made-up example packs** in the tests, `example-department` and `example-sector`, the second depending on the first and holding one rule pack. Their key ids are placeholders; nothing is signed.
- **The manifest schema's description of `core_role`** now names the core roles, `fource.identity.Role`, instead of an ADR about other role names. No shape changes.

The [pack system](../../../architecture/packs.md#checking-a-pack) page says what is checked and what is not yet.

No migration, no ledger type and no setting.

## Why

WP-PK-02, the pack loader, third branch, stacked on [`wp/WP-PK-02-reader`](2026-12-28-wp-wp-pk-02-reader.md) (`ff7ad7ba`).

It builds step 1 of decision D4 (check against the schemas) and the layers of D1 in the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`). It carries out the owner's answer 6 of 2026-12-27: JSON Schema is the only validation.

Where it differs from the build plan or goes further:

- **The `$` rule above** is not in the plan. A test found an id ending in a line break passing the schema.
- **A rule's problems are reported by the type it names,** also not in the plan: one wrong value was reported only as the whole rule matching none of the six shapes.
- **`fource-identity` is a dependency already,** though nothing imports it until the next branch checks `core_role` against `Role`.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/validate.py` | new: `load_pack`, `LoadedPack`, `manifest_problems`, `FORMATS` |
| `core/packs/src/fource/packs/errors.py` | `PackInvalid`, listing its problems as `PackUnreadable` does |
| `core/packs/src/fource/packs/__init__.py` | the public API |
| `core/packs/src/fource/packs/schemas/pack.schema.json` | the description of `core_role` |
| `core/packs/pyproject.toml`, `uv.lock` | `jsonschema` and `fource-identity` |
| `core/packs/tests/test_validate.py` | new tests |
| `core/packs/tests/fixtures/packs/` | new: the two example packs |
| `tools/repo_check.py` | imports `FORMATS` instead of defining it |
| `pyproject.toml` | `fource.packs` in the layers and Redis contracts |
| `core/packs/README.md` | the new API |
| `docs/architecture/packs.md` | checking a pack, what is still not built |
| `docs/architecture/repository.md` | the two contracts, where the `date-time` check lives |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The pack tests (`core/packs/tests`, with pytest) were run again on a copy of each of these commits before the push:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| Both packs load, the date-time format, every problem listed (`63ecd39b`; `319301b8`) | collection failed: `ImportError`, `PackInvalid` | 104 passed |
| A name ending in a line break (`7bfe69ec`; `f8346434`) | 1 failed, 104 passed | 105 passed |
| A rule pack is checked whatever its ending (`f4acbc1d`) | a test only: 106 passed on the code as it was | |
| A mistake inside a rule is reported where it is (`648bbcab`; `326ab835`) | 1 failed, 107 passed | 109 passed |

Broken on purpose, on a copy of `b5288183`, each then restored:

- The format check removed: `test_a_date_time_is_checked` failed.
- Rule pack problems dropped: four tests failed, among them `test_every_schema_problem_is_listed_with_its_file_and_place`.
- The `$` rule removed: `test_a_name_ending_in_a_line_break_is_refused` failed.
- Only `.yaml` files read as rule packs: `test_a_rule_pack_is_checked_whatever_its_ending` failed.
- A rule's problems with no fallback to the whole error: six tests failed.
- Any refusal of a `type` key taken to mean another shape: `test_a_label_with_a_type_key_is_not_taken_for_a_rule` failed.

A review before pushing read the branch as it was at `d163d641`, ran the tests of `core/packs` and `tools` (228 passed), pyright on the changed code, the import contracts, ruff, the neutrality check and the repo check, and found nothing important and three small points: only a `.yaml` rule pack was tested (`f4acbc1d`); a mistake inside a rule was reported as the whole rule (`648bbcab`, `326ab835`); and the `date-time` check takes a time without seconds or an offset, which the page now says, with no change in behaviour (`b5288183`).

Then, on Windows 11, the recipes of `just check`, one at a time, at `b5288183`:

- `lint`: 436 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 211 files scanned, 6 bundled services checked.
- `test`: 1685 passed, 125 deselected in 429 s.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- The PostgreSQL tests were not run: this branch changes no database code. Nor were the Redis and MinIO tests: it changes no Redis or file-store code.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, `wp/WP-PK-02-data`, `wp/WP-PK-02-reader` and this one, at `b5288183`:

- on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as 8bc5eba9)`.
- on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as 5e829a02), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `b5288183` adds only this entry and the log index's row. `tools/docs_check.py --base ff7ad7ba` and `tools/repo_check.py --commits ff7ad7ba..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 367 changed lines before this entry, without `uv.lock` (335 added, 32 removed: code 161, tests 165, docs 41), against the build plan's estimate of about 550.

## Decisions

- No ADR is added or followed by this branch. What a pack is checked against will be recorded in ADR-0019, the pack spec, which a later branch of WP-PK-02 writes.
- The owner's answer 6 of 2026-12-27: JSON Schema is the only validation.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

Licences: `fource-packs` now depends on `jsonschema` 4.26.0, already a development dependency of the repository, so nothing new is downloaded. It and what it needs, `attrs` 26.1.0, `referencing` 0.37.0, `rpds-py` 2026.9.1 and `jsonschema-specifications` 2025.9.1, are each MIT, read from the `License-Expression` of the installed package. `fource-identity` is this repository's own. `just licences` passes (above).

## Docs updated

`docs/architecture/packs.md`, `docs/architecture/repository.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing calls `load_pack` yet.** No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **What the schemas can't express is not checked yet:** versions and ranges, the manifest's own rules and the checks across files are the next branches'.
- **Only a folder named `rules/` is searched for rule packs,** until a later branch follows `contents`.
- **The repo check still reads and validates each `pack.yaml` its own way,** so it can accept a manifest `load_pack` refuses, until the next branch moves it.
- **A rule pack that cannot be parsed stops the check** with that one problem.
- **The `date-time` check is looser than RFC 3339:** it asks for neither seconds nor an offset.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; upgrading an active pack waits for Phase 3; and a pack id is not tied to its author until WP-PK-03, so another author's higher version of the same id could be installed and, once the first is retired, activated.
