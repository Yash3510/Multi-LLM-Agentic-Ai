---
title: "Knowledge: scanning and reading an upload"
type: log
status: implemented
owner: R1
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-KN-01-ingest
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, core/ledger, apps/server, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: scanning and reading an upload

## What changed

The worker now takes an uploaded text, Markdown or CSV file to `parsed`, or to `failed` with a reason. Before this an upload stayed `scanning`.

- **The `knowledge.ingest` job** copies the stored file out, scans it, reads it in a child process and records the pages, the scan's result, the reader and the hash of the text.
- **A flagged file is refused:** the document fails as `refused` and its file is deleted in the job's own transaction, with the `storage.erase` job that erases the bytes. What the scanner found is kept in `documents.scan_signature` and is in no ledger entry, reason, job error or answer of the API.
- **What no retry would mend fails at once** (`scan_limit`, `unreadable`, `timeout`, `page_limit`, `no_text`). A scanner or file store that can't answer leaves the document unfinished and the job is tried again, 5 attempts in all.
- **A job that has failed for good** shows its document as `failed` (`retries_exhausted`) with a reason, in the view and in the collection's counts.
- **One new ledger type,** `knowledge.document.parse`.

No migration, table, route or new third-party package.

## Why

WP-KN-01, ingest, seventh branch, stacked on [`wp/WP-KN-01-reader`](2026-12-27-wp-wp-kn-01-reader.md).

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D5 and D5a (what each scan result leaves, and a flagged file refused), D8 and D9 (reading in a child process, and storing its pages), and the job flow's copy and scan, read, record and failure steps, without OCR. From the owner's answers of 2026-12-26 it carries out answer 1 (a read document shows `parsed`), answer 2 (ClamAV in part 1) and answer 11 (the ledger types). From the review of the design: F8 (deleting is not erasing, which the queued job does), F9 (the lease counts one read deadline) and F12 (5 attempts).

Where it differs from the design and the build plan, or adds to them:

- **`Limits` gains `scan_seconds`,** the scanner's timeout, which the job's lease allows for.
- **The list answers with `DocumentSummary`,** which now carries the state, reason code and reason as shown, rather than a new `DocumentView`.
- **The scanner's version and the signature are cut to their columns' widths,** which PostgreSQL holds to.
- **The parse entry leaves out a ref that has no value;** `ocr_model` and `ocr_prompt` come with OCR.
- **The check for a database without the `documents` table** is the existing worker test, renamed and now run at migrations `0005` and `0010`.
- **A PostgreSQL test the plan doesn't list:** the worker reads an upload as the app role.

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/src/fource/knowledge/ingest.py` | new: the handler and `knowledge_jobs` |
| `core/knowledge/src/fource/knowledge/documents.py` | the state as shown, `effective_state` |
| `core/knowledge/src/fource/knowledge/collections.py` | a failed job's document is not counted as being read |
| `core/knowledge/src/fource/knowledge/runner.py` | `Limits.scan_seconds` |
| `core/knowledge/src/fource/knowledge/__init__.py` | the public API |
| `core/knowledge/tests/test_ingest.py` | new: ingest through a real worker and reading child, with a stand-in scanner |
| `core/knowledge/tests/test_documents.py`, `test_reader.py` | the state as shown; the new limit |
| `core/knowledge/README.md` | the new public API |
| `core/ledger/src/fource/ledger/chain.py` | `knowledge.document.parse` |
| `apps/server/src/fource/server/worker.py` | runs the knowledge jobs; refuses a database without `documents` |
| `apps/server/src/fource/server/routes/knowledge.py` | the view answers with the state as shown |
| `apps/server/tests/test_worker.py`, `test_knowledge.py`, `test_postgres.py` | the worker command, the view and PostgreSQL |
| `docs/architecture/knowledge.md`, `jobs.md`, `ledger.md`, `api.md`, `docs/state.md` | ingest |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

For the job, the state as shown and the worker, the tests came before the code. Each test commit and the code commit that answers it were run again at those commits before the push:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| Ingest (`8a46545b`, `601cf31a`, answered by `214794ad` to `94d193f1`) | at `601cf31a`, collection failed: `ImportError`, `ingest_handler` | 10 passed |
| The state as shown (`a3ce4760`, `d8a09634`) | 2 failed, 15 passed | 17 passed |
| The worker (`5bf3459e`, `aa4e31be`) | 2 failed, 10 passed | 12 passed |

Two tests were written after the code. The PostgreSQL one (`f942d858`) was not seen failing. The view's (`c27ec3b3`) answers the review below and fails when the route is put back to the row's state.

A review before pushing read the branch as it was at `b5181b10` and found no important fault and three small ones: the view had no test of its own for a job that failed for good (`c27ec3b3`), the docs said every scanned file becomes `parsing` (`091b50a4`), and the branch's size (below).

Broken on purpose at `091b50a4`, each then restored:

- The record's update not skipping a removed document: the `removed-while-it-is-read` case failed.
- A flagged file not deleted: `test_a_flagged_file_is_refused_and_its_bytes_deleted` failed.
- The counts ignoring the job's state: both cases of `test_a_document_whose_job_failed_for_good_shows_failed` failed.
- The worker not looking at `documents` before it starts: the `0010` case of the worker's missing-table test failed.
- The view answering with the row's state: `test_a_document_whose_job_failed_for_good_is_answered_as_failed` failed.

Then, at `091b50a4`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 399 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 81 components checked, 191 files scanned, 6 bundled services checked.
- `test`: 1477 passed, 125 deselected in 257 s.
- `web-e2e`: 101 passed in 1.8 min.
- The PostgreSQL tests, against a local PostgreSQL 18: 63 passed, 1539 deselected in 43 s.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eighteen gateway branches, the first six ingest branches and this one, at `091b50a4`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `091b50a4` adds only this entry and the log index's row. No test called a model, no model server was started, and the live tests were not run. Ingest was not run against a real clamd: its tests use a stand-in scanner or `FOURCE_KNOWLEDGE_SCANNER=none`, and no EICAR file was put through it.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), accepted: ingest and malware scanning. This branch changes nothing in it.
- The ledger type `knowledge.document.parse` is one of the five `knowledge.*` types the project lead approved on 2026-12-26 (answer 11).

## Docs updated

`docs/architecture/knowledge.md`, `jobs.md`, `ledger.md`, `api.md`, `docs/state.md`, `core/knowledge/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The branch is much larger than `AGENTS.md` asks.** It changes 709 lines before this entry, against about 400 (the build plan expected about 420): tests are 380 of them, code 266 and docs 63. It is kept as one branch, and the owner has not accepted that size.
- **Two commits are over about 100 lines,** both tests alone: `8a46545b` changes 149 and `601cf31a` 110.
- **The worker holds every job for ingest's lease,** 14 minutes by default, so after a lost worker any job, an erase among them, may wait that long.
- **A document whose job failed for good** keeps `scanning` or `parsing` in its row until the same content is uploaded again. Retry and removal come with a later branch.
- **Only text kinds are read:** PDF, Office and OCR come with later branches.
