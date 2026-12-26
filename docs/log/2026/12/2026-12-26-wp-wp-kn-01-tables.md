---
title: "Knowledge: the package and its three tables"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-KN-01-tables
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, apps/server, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: the package and its three tables

## What changed

4CE has tables for collections of documents and for what reading a document leaves behind. Nothing fills them yet: there is no route, upload, scan, parsing or OCR.

- **A new package, `core/knowledge`,** between `fource.server` and `fource.storage` and `fource.models` in the layers contract, with its public-API contract and a place in the Redis, S3 and HTTP client contracts.
- **Three tables, by migration `0011`:** `collections`, `documents` and `document_pages`, each under forced row-level security on PostgreSQL. The app role has no `DELETE` on collections or documents, and on SQLite two triggers refuse one, because ledger entries will name these rows. Pages may be deleted.
- **One live document per content.** A partial unique index, on both engines, lets a collection hold each SHA-256 once among documents neither removed nor `failed`.
- **The values the rows may hold:** the four classification levels, the document states, thirteen reasons for a failure, the scan results and the page sources, each refused by a `CHECK` when it is none of them.

After pulling, run `just migrate`.

## Why

WP-KN-01, ingest, first branch, stacked on [`wp/WP-MD-01-model-list`](2026-12-26-wp-wp-md-01-model-list.md). The stack is on the model gateway because OCR will call it.

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D1 (a package of its own), D7 (the duplicate index), D9 (pages of positioned blocks), D12 (classification stored and not enforced) and D13 (a collection's creator owns it). From the owner's answers of 2026-12-26 it takes the `parsed` state (answer 1), the creator as owner (answer 3), the pages waiting for or read by OCR (answer 7) and the `ocr_limit` code (answer 12). From the review of the design: the migration is `0011` after `0010` (F1), SQLite refuses a `DELETE` too (F11), and a cut OCR answer has its own code, `ocr_cut` (F14).

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/pyproject.toml`, `core/knowledge/src/fource/knowledge/__init__.py`, `py.typed` | new: the package and its public API |
| `core/knowledge/src/fource/knowledge/values.py` | new: the values the tables hold |
| `core/knowledge/src/fource/knowledge/models.py` | new: the three tables |
| `core/knowledge/tests/conftest.py`, `test_models.py`, `test_knowledge.py` | new: the tables' rules on SQLite, and the public API's test |
| `core/knowledge/README.md` | new |
| `apps/server/src/fource/server/migrations/versions/0011_create_knowledge.py` | new: the migration |
| `apps/server/src/fource/server/migrations/env.py` | the three models |
| `apps/server/pyproject.toml` | the server depends on the package |
| `apps/server/tests/test_migrate.py`, `test_postgres.py` | the migrated tables on each engine |
| `pyproject.toml`, `uv.lock` | the import contracts and the new workspace package |
| `docs/architecture/knowledge.md` | new page |
| `docs/architecture/database.md`, `repository.md`, `api.md`, `overview.md`, `README.md`, `docs/README.md` | the tables, the migration, the layer and the new page |
| `docs/state.md` | ingest is being built |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code. The branch was built on the tip of `wp/WP-MD-01-live-tests` and moved onto `wp/WP-MD-01-model-list` by a rebase with no conflict before its first push, so these runs, and the ones broken on purpose below, were on the earlier base:

- `core/knowledge/tests/test_models.py`, before the models: collection failed with `ImportError: cannot import name 'Collection'`. After: 5 passed, 4 of them new.
- `apps/server/tests/test_migrate.py`, before migration `0011`: 4 failed, 10 passed. After: 14 passed.
- The two PostgreSQL tests of these tables, before the migration: both failed, `relation "collections" does not exist`.

Broken on purpose, each then restored:

- `state <> 'failed'` out of the model's partial index: `test_one_live_document_per_content_in_a_collection` failed.
- The classification `CHECK` off the `collections` model: `test_a_classification_is_one_of_the_four_levels` failed.
- The SQLite no-delete trigger on `collections` only: `test_collections_and_documents_are_never_deleted_on_sqlite` failed.
- `DELETE` on `documents` granted to the app role: both PostgreSQL tests failed.

A review before pushing read the branch's changes and found no correctness or security bug. It compared the migrated SQLite database with the models (no difference) and saw the duplicate test fail with `removed_at IS NULL` out of the model's index. It found two small things, both fixed: the shared test fixture left it to other modules to register some tables (`8c6884b7`: 4 tables with the fixture loaded alone before, 11 after), and the knowledge page spoke of code that doesn't exist yet in the present tense (`96547c2b`). It also found the branch and some commits too large (below).

Then, at `96547c2b`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 370 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 81 components checked, 169 files scanned, 5 bundled services checked. No new third-party package.
- `test`: 1342 passed, 122 deselected in 228 s.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server).
- `pytest -m postgres`, what `just test-postgres` runs: 60 passed, 1404 deselected in 48 s against a local PostgreSQL 18.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eighteen gateway branches and this one, at `96547c2b`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `96547c2b` adds only this entry and the log index's row. No test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0044](../../../adr/0044-file-storage-behind-one-interface.md): a document points at a stored file.
- None new. ADR-0049, the record of ingest's decisions, arrives with the next branch.

## Docs updated

`docs/architecture/knowledge.md` (new), `database.md`, `repository.md`, `api.md`, `overview.md`, the two indexes, `core/knowledge/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The branch is larger than `AGENTS.md` asks.** It changes 827 lines without `uv.lock` (861 with it), before this entry, against about 400. The tests are 358 of them; the code, configuration and docs alone are 469. It is kept as one branch, and the owner has not accepted that size.
- **Commits over about 100 lines:** `test(knowledge): the rules the tables enforce` (157), `feat(knowledge): collections, documents and their pages` (135), `feat(server): migration 0011 creates the knowledge tables` (134) and the generated scaffold (103 with its `uv.lock` lines).
- Nothing creates a row yet. Upload, the scan, ingest, parsing, OCR, retry and removal come on the branches after this one.
- A foreign key doesn't check the organisation: the code that adds a document has to find the collection in the organisation's session first.
- Classification is stored and nothing reads it.
