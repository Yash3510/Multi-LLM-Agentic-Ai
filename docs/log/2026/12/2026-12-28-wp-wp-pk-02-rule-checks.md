---
title: "Pack system: rule packs checked across files, and namespaced ids"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-PK-02-rule-checks
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: rule packs checked across files, and namespaced ids

## What changed

`load_pack` now refuses what only shows when a pack's files are read against one another, and gives a pack's subjects and roles with the pack's id in front. No route, command or table changes, and nothing installs a pack.

- **Rule packs from `contents`.** The rule packs are the `.yaml`, `.yml` and `.json` files directly in the folder `contents` names for the rules, not only in one named `rules/`. One function picks them and returns them in path order, which `LoadedPack.rule_packs` keeps.
- **Across files:** a folder at `packs/<kind>/<id>` is named by the manifest's `id` and `kind`; a rule pack is in its own pack's namespace, in the file named by its id, and alone under that id; and every other data file must parse.
- **Inside a rule pack:** parameter and rule ids are used once and only as declared, a `date` rule's `reference` is `run_date` or a parameter, a test names only declared readings and rules, and `effective_from` is a date in the calendar. A rule pack without `approved_by` still loads.
- **Namespacing:** `qualified` gives `<pack id>/<local id>`, and `LoadedPack.subjects` and `.roles` carry such ids, so two packs that both declare `record` and `preparer` stay apart.

The [pack system](../../../architecture/packs.md#across-files) page says what is checked.

No migration, no ledger type, no setting and no new dependency.

## Why

WP-PK-02, the pack loader, fifth branch, stacked on [`wp/WP-PK-02-manifest-checks`](2026-12-28-wp-wp-pk-02-manifest-checks.md) (`03d9f2a1`).

It builds step 3 of decision D4 (what the schemas can't check across files) and D5 (namespacing) in the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`). The acceptance's clash of local ids is what the namespacing test holds.

One change the pack signing design (WP-PK-03) asked for is made here: activation will compare the parsed rule packs it stored with the stored files, so it has to pick the files as the loader did. `rule_pack_paths`, in `validate.py`, takes the paths and `contents` and returns them in path order, for that later branch to call.

Choices the build plan leaves open:

- **A check beyond a schema waits for its document to pass the schema,** so it never meets a wrong type: the checks against the manifest's `id` and `kind` wait for the manifest, and the checks inside a rule pack wait for that rule pack.
- **The data file endings are now one constant,** `DATA_ENDINGS` in `data.py`, used by the reader and the checks.
- **A test of its own** holds that the picker takes only files directly in the rules folder. Reading a folder already refuses a folder inside it, but the picker will also run on stored paths.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/validate.py` | rule packs from `contents`, the checks across files, namespaced `subjects` and `roles` |
| `core/packs/src/fource/packs/ids.py` | new: `qualified` |
| `core/packs/src/fource/packs/data.py` | `DATA_ENDINGS` |
| `core/packs/src/fource/packs/__init__.py` | exports `qualified` |
| `core/packs/tests/test_validate.py` | new tests |
| `core/packs/README.md` | the new API |
| `docs/architecture/packs.md` | checking a pack, across files, namespacing |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of `core/packs` were run again with pytest on a copy of each of these commits before the push.

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| Rule packs from `contents` (`9686a736`; `5ddec106`) | collection failed: `ImportError`, no `rule_pack_paths` | 144 passed |
| The checks across files (`f604437c`; `3d47d08e`, then `4f73c2cd`) | 12 failed, 145 passed | after the first 7 failed, 150 passed (the checks inside a rule pack); after the second 157 passed |
| Namespacing (`b9c3e787`; `48f8bcfe`) | 1 failed, 157 passed: `LoadedPack` had no `subjects` | 158 passed |
| Only files directly in the rules folder (`4c462a9e`) | a test only: 158 passed on the code as it was | |

The test that a rule pack without `approved_by` loads passed before the code, as a guard should.

Broken on purpose, at `4c462a9e`, each then restored:

- The picker left unsorted, or taking nested files: `test_rule_packs_are_picked_in_path_order` failed.
- `rules/` written into the code again: `test_the_rules_folder_is_the_one_contents_names` failed.
- The other data files not parsed: `test_every_data_file_is_parsed` failed.
- The namespace check off: its case of the across-files test failed.
- The namespace check not waiting for a manifest that passes its schema: three tests failed (the date-time, the label with a `type` key, the trailing line break).
- `run_date` no longer a reference: two across-files cases failed.
- The folder-name rule applied to any folder: 27 failed, `test_a_pack_under_packs_sits_in_its_kind_and_id_folders` among them.
- `qualified` giving back the local id: `test_ids_are_namespaced_by_their_pack` failed.

A review before pushing read the branch at `4c462a9e`, ran the tests of `core/packs` (158 passed), pyright on it, ruff, the neutrality check and the repo check, tried edge cases with a script and found nothing to change. It also removed, one at a time, each of the two places where a rule pack's checks wait for its schema: two tests failed each time.

Then, on Windows 11, the recipes of `just check`, one at a time, at `4c462a9e`:

- `lint`: 442 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 215 files scanned, 6 bundled services checked.
- `test`: 1738 passed, 125 deselected in 382 s.
- `web-e2e`: 101 passed in 1.7 min.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- The PostgreSQL tests were not run: this branch changes no database code. Nor were the Redis and MinIO tests: it changes no Redis or file-store code.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, `wp/WP-PK-02-data`, `wp/WP-PK-02-reader`, `wp/WP-PK-02-schemas`, `wp/WP-PK-02-manifest-checks` and this one, at `4c462a9e`:

- on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as a5fc3721)`.
- on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as b1fdffdb), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `4c462a9e` adds only this entry and the log index's row. `tools/docs_check.py --base 03d9f2a1` and `tools/repo_check.py --commits 03d9f2a1..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 346 changed lines before this entry, without `uv.lock` (315 added, 31 removed: code 173, tests 136, docs 37), against the build plan's estimate of about 600.

## Decisions

- No ADR is added or followed by this branch. What a rule pack must hold across files, and how ids are namespaced, will be recorded in ADR-0019, the pack spec, which a later branch of WP-PK-02 writes.
- The owner's answer 6 of 2026-12-27 holds: JSON Schema is the only schema validation; what it can't say is checked in code, with no second model of a rule pack.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

Licences: no dependency is added.

## Docs updated

`docs/architecture/packs.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing calls `load_pack` yet.** No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **A pack id is not tied to its author until WP-PK-03,** so another author's folder can take the same id and its namespace. Once packs can be installed, a higher version of it could be installed and, after the first is retired, activated.
- **A check beyond a schema waits for that schema to pass,** so an author with both kinds of mistake sees the schema's first.
- **The other data files are only read as data:** their folders have no schema yet.
- **A rule's full id** (`<rule pack>/<rule id>`) is not given by anything yet; `LoadedPack` namespaces subjects and roles, and a rule pack's id is already written that way.
- **The repo check reads only `pack.yaml`,** so none of the checks across files run there.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; and upgrading an active pack waits for Phase 3.
