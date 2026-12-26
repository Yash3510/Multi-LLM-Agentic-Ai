---
title: "Knowledge: creating, listing and viewing collections"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-KN-01-collections
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, core/ledger, apps/server, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: creating, listing and viewing collections

## What changed

A signed-in, approved account can create a collection, list its organisation's collections and view one. No document can be added to a collection yet: there is no upload, scan, parsing or OCR.

- **Three routes,** all for approved accounts: `GET /api/collections`, `POST /api/collections` (with the CSRF header) and `GET /api/collections/{id}`. Whoever creates a collection owns it, whatever their role. The view says whether this person may upload to it: its owner or an Admin.
- **In `core/knowledge`,** `create_collection`, `get_collection`, `collection_summary` and `list_collections`, the rules for a name and a description, `may_manage`, and three errors: `collection_not_found` (404), `collection_name_taken` (409) and `not_collection_owner` (403, which no route sends yet).
- **One new ledger type,** `knowledge.collection.create`, with the collection's id and level as its refs and no hash. The name and the description are never in an entry.
- **ADR-0049,** proposed: the record of ingest's decisions, written whole.

No migration and no new third-party package. A database must be at `0011` (`just migrate`), or the three routes answer `setup_incomplete`.

## Why

WP-KN-01, ingest, second branch, stacked on [`wp/WP-KN-01-tables`](2026-12-26-wp-wp-kn-01-tables.md).

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D12 (a classification is stored and not enforced), D13 (who may create, read and manage a collection) and D15 (the record, ADR-0049). From the owner's answers of 2026-12-26 it carries out answer 3 (any approved account creates and owns) and answer 11 (the ledger types), and ADR-0049 records answers 1 to 4, 6, 7, 11, 12 and 13. From the review of the design: the ledger types are written down with the owner's approval and its date (F6), and ClamAV, GPL-2.0-only, is stated to extend the separate-service class (F7).

Where it differs from the build plan:

- **Creating takes the organisation's lock, not a savepoint.** The plan asked for an insert inside `begin_nested()`. On SQLite a savepoint opened before any write is committed at its release, so a caller that then rolled back would keep the collection without undoing anything else. `lock_org`, then a look for the name, then the insert is the pattern the code already uses for a check followed by a write.
- **The view answers `documents: []` and `limits.kinds: []`,** with the file store's cap as `max_bytes`. Kinds, the knowledge cap and documents arrive with upload.
- **`CollectionSummary` also carries the owner's display name,** which the wire shape needs.
- **`docs/state.md` changed by one sentence,** though the plan does not list it for this branch: it said nothing fills the tables.
- **Tests the plan did not list:** a rolled-back creation, the description's rules, the 422 cases, `setup_incomplete` on a database at `0010`, and one PostgreSQL test.

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/src/fource/knowledge/collections.py` | new: create, read, list, `may_manage`, the name and description rules |
| `core/knowledge/src/fource/knowledge/errors.py` | new: the three errors |
| `core/knowledge/src/fource/knowledge/__init__.py`, `models.py` | the public API; the two lengths as named values |
| `core/knowledge/tests/test_collections.py` | new |
| `core/knowledge/README.md` | the new public API |
| `core/ledger/src/fource/ledger/chain.py` | the entry type |
| `apps/server/src/fource/server/routes/knowledge.py` | new: the three routes and their wire shapes |
| `apps/server/src/fource/server/main.py` | the router |
| `apps/server/tests/test_knowledge.py` | new: the routes and their guards |
| `apps/server/tests/test_postgres.py` | one test: a collection as the app role |
| `docs/adr/0049-ingest-and-malware-scanning.md`, `docs/adr/README.md` | new record and its row |
| `docs/architecture/api.md`, `knowledge.md`, `ledger.md`, `docs/state.md` | the routes, the codes, the type, what is built |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code, except the PostgreSQL one. Each test commit and the code commit that answers it were run again at those commits before the push:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| Creating a collection (`a8fc8739`, `3c5f7f82`) | collection failed: `ImportError`, `CollectionNameTaken` | 11 passed |
| Reading and listing (`1039a84c`, `b69853b1`) | collection failed: `ImportError`, `collection_summary` | 18 passed |
| The create and list routes (`58734d84`, `a20cdda5`) | 9 failed | 8 passed, 1 failed |
| The view route (`401321f3`, `1d0824de`) | 5 failed, 8 passed | 13 passed |

The one test still failing at `a20cdda5` also asks for the view route, which `1d0824de` adds.

Broken on purpose, each then restored:

- A savepoint insert in place of the organisation's lock: `test_a_rollback_takes_the_collection_with_its_entry` failed.
- `may_manage` always true: two of its cases and `test_the_view_says_who_may_upload` failed.
- Removed documents counted: `test_the_list_counts_each_collections_live_documents` failed.
- The view route guarded by `SignedIn` only: `test_a_waiting_account_is_refused_and_a_signed_out_one_too` failed. `test_guard.py` did not (below).
- The owner's display name out of the query's `GROUP BY`: the PostgreSQL test failed with `ProgrammingError`.

A review before pushing read all of the branch's changes as they then were and found no bug and no security or privacy gap. It found four small things. Two were stale sentences in `knowledge.md`, both fixed (`994ff98c`, `fafd00ef`). The other two are under known limits.

Then, at `fafd00ef`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 377 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 81 components checked, 174 files scanned, 5 bundled services checked.
- `test`: 1373 passed, 123 deselected in 236 s.
- `web-e2e`: 101 passed in 1.8 min (49 desktop, 49 tablet, 3 server).
- `pytest -m postgres`, what `just test-postgres` runs: 61 passed, 1435 deselected in 43 s against a local PostgreSQL 18.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eighteen gateway branches, `wp/WP-KN-01-tables` and this one, at `fafd00ef`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `fafd00ef` adds only this entry and the log index's row. No test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), proposed: ingest and malware scanning. It holds the five `knowledge.*` ledger types, which the owner approved as tabled on 2026-12-26 (answer 11). This branch adds the first of them, with those refs.

## Docs updated

`docs/adr/0049-ingest-and-malware-scanning.md` (new), `docs/adr/README.md`, `docs/architecture/api.md`, `knowledge.md`, `ledger.md`, `core/knowledge/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The branch is larger than `AGENTS.md` asks.** It changes 953 lines before this entry, against about 400: tests are 466 of them and ADR-0049 is 68. It is kept as one branch, and the owner has not accepted that size.
- **Commits over about 100 lines:** `test(server): creating and listing collections` (159), `test(knowledge): creating a collection` (108) and `test(knowledge): reading and listing collections` (106). They were left whole rather than rewriting the branch.
- **`test_guard.py` does not check these routes on this branch's own tree:** its walk over the routes skips those added with `include_router`, so it misses them and every other router's. `test_knowledge.py` covers the collection routes' guards. The walk is already fixed by `12c4ca1e` on `wp/WP-ID-02-role-guard`, which lands below this branch; that file, taken from the simulated landed stack and run against this branch's code, passed (10 tests), and failed (5) with the view route weakened to `SignedIn`.
- A name is unique exactly as written, so "Handbooks" and "handbooks" can both exist.
- `owner.name` is empty for an account made without a display name; the web app has to allow for that.
- A savepoint that is the first write of a SQLite session is committed at its release, so the upload step must write before it opens one.
- Nothing adds a document yet, and `not_collection_owner` is not sent until a route changes a collection.
- Ownership can't be handed over; an Admin can still manage every collection.
