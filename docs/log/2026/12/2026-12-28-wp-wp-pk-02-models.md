---
title: "Pack system: the tables for installed pack versions"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-PK-02-models
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: the tables for installed pack versions

## What changed

`fource.packs` now models the two tables that will hold what an organisation has installed. No migration makes them on a server yet, nothing writes to them, and no route, command, ledger type or setting changes.

- **`PackVersion` (`pack_versions`)** is one installed version of a pack: its pack id, version, hash, kind and risk tier, the manifest without its signatures, the signatures in a column of their own, the rule packs as parsed, and whether it is the active version.
- **`PackVersionFile` (`pack_files`)** is one file of a version, with its bytes.
- **The database refuses** the same version of a pack twice in one organisation, a second active version of a pack in one organisation, a kind other than `sector` or `cross`, a risk tier outside 1 to 3, and the same path twice in one version.
- **`fource-packs` depends on `fource-db`, `fource-ledger` and SQLAlchemy.** Nothing uses the ledger package yet; installing will write an entry.

The [pack system](../../../architecture/packs.md#the-tables) page lists the columns and what may never change.

## Why

WP-PK-02, the pack loader, sixth branch, stacked on [`wp/WP-PK-02-rule-checks`](2026-12-28-wp-wp-pk-02-rule-checks.md) (`cc546a6e`).

It builds the models of the "Data model" section of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`): decisions D9 (two tables per organisation, in PostgreSQL), D10 (a later copy may add signatures, so they have their own column) and D12 (one active version of a pack). It carries out the owner's answers of 2026-12-27: pack files are stored in PostgreSQL (6), one version is active at a time (4), and any valid pack installs, signed or not, with a later copy adding signatures (2).

Two rows can't be allowed even when two requests both pass a check in code, one version stored twice and two active versions, so the database holds those rules itself.

Choices where the build plan differs or leaves it open:

- **The file's model is `PackVersionFile`,** not `PackFile` as the plan names it: `fource.packs.PackFile` is already a file as read from a folder. The table is `pack_files`, as planned, and later branches use the new model name.
- **`installed_by`, `activated_by` and `activated_at` may be null,** as may `install_seq`, which is known only once the install's ledger entry is written.
- **The test fixture makes no job table,** which the plan lists: the pack system has no jobs.
- **The tier test also tries 0,** besides the plan's 4.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/models.py` | new: `PackVersion`, `PackVersionFile` |
| `core/packs/src/fource/packs/__init__.py` | exports both |
| `core/packs/src/fource/packs/validate.py` | a comment: the columns it speaks of now exist |
| `core/packs/pyproject.toml`, `uv.lock` | `fource-db`, `fource-ledger`, `sqlalchemy[asyncio]` |
| `core/packs/tests/test_models.py` | new tests |
| `core/packs/tests/conftest.py` | `anyio_backend` and `orgs`, a SQLite database with two organisations |
| `core/packs/README.md` | the new models |
| `docs/architecture/packs.md` | the tables, and what is still not built |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests of `core/packs` were run again with pytest at the test commit and at the code commit before the push.

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| The rules the tables enforce, 4 tests in 6 cases (`e448abc9`; `de2c7a7c`) | loading `conftest.py` failed: `ImportError: cannot import name 'PackVersion' from 'fource.packs'` | 164 passed |

Broken on purpose, on the finished models, one at a time, each then restored:

- No unique `(org_id, pack_id, version)`: `test_a_version_is_installed_once_per_organisation` failed.
- That constraint without `org_id`: it and `test_one_active_version_per_pack` failed.
- The active index not partial: the version, one-active and path tests failed.
- The active index without `org_id`: `test_one_active_version_per_pack` failed.
- The tier check as `<= 3`: the case with tier 0 failed.
- No kind check: the case with kind `other` failed.
- No unique `(version_id, path)`: `test_a_path_is_unique_within_a_version` failed.

A review before pushing read the branch at `79cea05b` against the design and the plan, ran the new tests (6 passed), pyright on `core/packs`, the neutrality check and the repo check, and broke two more things, each then restored: with the tier check as `risk_tier >= 1` the case with tier 4 failed, and with the active index not unique `test_one_active_version_per_pack` failed. It found one thing to change: the page and the models' docstring said ledger entries name a version "by its id", but the approved entries hold the pack id, the version and the hash, and no row's id. `b0025b51` says so; no code changed.

Then, on Windows 11, the recipes of `just check`, one at a time, at `b0025b51`:

- `lint`: 445 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 217 files scanned, 6 bundled services checked.
- `test`: 1744 passed, 125 deselected in 390 s.
- `web-e2e`: 101 passed in 1.8 min.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- The PostgreSQL tests were not run: this branch changes no database code that a server runs (no migration, and nothing reads or writes the tables). Nor were the Redis and MinIO tests: it changes no Redis or file-store code.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, `wp/WP-PK-02-data`, `wp/WP-PK-02-reader`, `wp/WP-PK-02-schemas`, `wp/WP-PK-02-manifest-checks`, `wp/WP-PK-02-rule-checks` and this one, at `b0025b51`:

- on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as e7601075)`.
- on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as 39582e20), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `b0025b51` adds only this entry and the log index's row. `tools/docs_check.py --base cc546a6e` and `tools/repo_check.py --commits cc546a6e..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 236 changed lines before this entry, without `uv.lock` (229 added, 7 removed: code 97, tests 111, docs 28), against the build plan's estimate of about 450.

## Decisions

- No ADR is added or followed by this branch. ADR-0019, the pack spec, which a later branch of WP-PK-02 writes, will record that pack files are stored in PostgreSQL.
- The owner's answers 2, 4 and 6 of 2026-12-27 are carried out (above).
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

Licences: `fource-db` and `fource-ledger` are this repository's own packages. SQLAlchemy (`sqlalchemy[asyncio]>=2.1.4`, as the other core packages have it; 2.1.5 locked) is MIT and the greenlet it brings (3.5.6) is MIT AND PSF-2.0, each read from the `License-Expression` of its installed metadata. Both were already locked, so no new third-party package enters `uv.lock`; `just licences` passes (above).

## Docs updated

`docs/architecture/packs.md`, `core/packs/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The tables exist only in test databases made from the models.** The next branch adds the migration, with row-level security, the grants and the SQLite triggers; until then nothing but this page stops a row being deleted or a file changed.
- **No check compares the models with the migrations** (the repository has none), so the two have to be kept in step by that branch's own tests.
- **The constraints were tried on SQLite only.** The partial index's PostgreSQL form is not tested until the migration exists.
- **Nothing writes to the tables yet.** No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **A pack id is not tied to its author until WP-PK-03,** so another author's folder can take the same id. Once packs can be installed, a higher version of it could be installed and, after the first is retired, activated.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; and upgrading an active pack waits for Phase 3.
