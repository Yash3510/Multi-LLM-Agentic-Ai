---
title: "Pack system: the migration that creates the pack tables"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-PK-02-migration
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, packs]
---

# Pack system: the migration that creates the pack tables

## What changed

A server now makes the two tables that hold installed packs. Nothing reads or writes them yet, and no route, command, ledger type or setting changes.

- **Migration `0012`** creates `pack_versions` and `pack_files`, each under forced row-level security. Run `just migrate` after pulling.
- **On PostgreSQL** the app role is granted `SELECT`, `INSERT` and `UPDATE` on `pack_versions` and only `SELECT` and `INSERT` on `pack_files`: it can delete from neither and can't change a file.
- **On SQLite,** which has no roles, the triggers `pack_versions_no_delete`, `pack_files_no_delete` and `pack_files_no_update` refuse the same.
- **One partial unique index,** `pack_versions_one_active`, allows one active version of a pack in an organisation.
- **The server depends on `fource-packs`,** and the two models join the migration environment's list.

The [database](../../../architecture/database.md#migrations) and [pack system](../../../architecture/packs.md#the-tables) pages say the same.

## Why

WP-PK-02, the pack loader, seventh branch, stacked on [`wp/WP-PK-02-models`](2026-12-28-wp-wp-pk-02-models.md) (`04a9abbd`).

It builds the database's side of the "Data model" section of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 9): decisions D9 (two tables per organisation, in PostgreSQL), D10 (a later copy may add signatures, so `pack_versions` may be updated) and D12 (one active version of a pack). It carries out the owner's answers of 2026-12-27: pack files are stored in PostgreSQL (6), one version is active at a time (4), and any valid pack installs, signed or not, with a later copy adding signatures (2).

The models' own tests make their tables from the models and never see a migration, and ledger entries will name a version by its pack id, version and hash, so the rules no code path may break (no delete, no change to a file) are held by the database itself.

The number is `0012` because the newest migration on the branch below is `0011`.

Where the build plan leaves it open:

- **Two SQLite tests beyond the plan's:** one holds the migrated columns to the models' names, one has the migrated database refuse what the models refuse. The repository has no other check that models and migrations agree.
- **The PostgreSQL test installs an inactive second version** before trying a second active one, so an index that lost its `WHERE` clause fails it (`b364deb1`).
- **`active` has no server default,** as `users.is_active` has none (`0002`).
- **The API page changed too** (one sentence about `0012`), besides the two pages the plan names for this step.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/migrations/versions/0012_create_packs.py` | new: the two tables, the index, the grants and policies, the SQLite triggers |
| `apps/server/src/fource/server/migrations/env.py` | `PackVersion` and `PackVersionFile` in `MODELS` |
| `apps/server/pyproject.toml`, `uv.lock` | `fource-packs` |
| `apps/server/tests/test_migrate.py` | the new tables, and three tests of `0012` on SQLite |
| `apps/server/tests/test_postgres.py` | two tests of the pack tables |
| `docs/architecture/database.md` | the migration, its grants and triggers, what a batch rebuild must recreate |
| `docs/architecture/packs.md` | the migration makes the tables; what the database holds and what only code does |
| `docs/architecture/api.md` | `0012` adds the pack tables |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The two test commits were run again before the push.

| Tests | At the test commit | With the migration |
| --- | --- | --- |
| `test_migrate.py` (`386ae6fe`; `0a92ee2e`) | 4 failed, 13 passed: `sqlite3.OperationalError: no such table: pack_versions` | pass |
| The two PostgreSQL tests (`ee8bd4ba`; `0a92ee2e`) | 2 failed, 60 deselected: `relation "pack_versions" does not exist` | pass |

Broken on purpose, one at a time, each then restored:

- SQLite, no `UPDATE` trigger on `pack_files`, no `DELETE` trigger on `pack_versions`, or none on `pack_files`: each failed `test_pack_versions_and_files_are_never_deleted_on_sqlite`.
- SQLite, no `risk_tier` check, an active index that is not unique, or no unique `(version_id, path)`: each failed `test_0012_refuses_what_the_models_refuse`.
- SQLite, a misnamed column: `test_0012_makes_the_columns_the_models_name` failed.
- PostgreSQL, the active index without its `WHERE` clause: `test_the_app_role_cannot_reach_another_organisations_packs` failed.
- PostgreSQL, `UPDATE` also granted on `pack_files`: both new tests failed.

A review before pushing read all of the branch's changed lines against the design and the plan and compared a migrated SQLite database with the models. It ran `test_migrate.py` and `test_models.py` (23 passed), the two new PostgreSQL tests with the knowledge tables' one (3 passed), the repo check, the neutrality check, ruff and pyright, and found nothing to change.

Then, on Windows 11, at `0e7b5328`:

The recipes of `just check`, one at a time:

- `lint`: 447 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 218 files scanned, 6 bundled services checked.
- `test`: 1747 passed, 127 deselected in 402 s.
- `web-e2e`: 101 passed in 1.8 min.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server: 65 passed, 1809 deselected in 50 s, first time. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the six earlier pack branches and this one, at `0e7b5328`:

- on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as 376f33de)`.
- on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as 97116119), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `0e7b5328` adds only this entry and the log index's row. `tools/docs_check.py --base 04a9abbd` and `tools/repo_check.py --commits 04a9abbd..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 279 changed lines before this entry, without `uv.lock` (271 added, 8 removed: code 98, tests 162, docs 19), against the build plan's estimate of about 550.

## Decisions

- No ADR is added or followed by this branch. ADR-0019, the pack spec, which a later branch of WP-PK-02 writes, will record that pack files are stored in PostgreSQL.
- The owner's answers 2, 4 and 6 of 2026-12-27 are carried out (above).
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).
- No ledger entry type is added: `pack.install` comes with installing.

## Docs updated

`docs/architecture/database.md`, `docs/architecture/packs.md`, `docs/architecture/api.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The database lets the server update any column of a version.** Which columns may change (signatures, `install_seq` once, `active` and its times) is held only by the code that writes them.
- **Nothing reads or writes the tables yet.** No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **A pack id is not tied to its author until WP-PK-03,** so another author's folder can take the same id. Once packs can be installed, a higher version of it could be installed and, after the first is retired, activated.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; and upgrading an active pack waits for Phase 3.
