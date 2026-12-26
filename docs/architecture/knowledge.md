---
title: Knowledge
type: architecture
status: active
owner: R1
updated: 2026-12-26
covers:
  - core/knowledge/
tags: [4ce, architecture, knowledge, storage]
---

# Knowledge

How 4CE keeps collections of documents and what reading them leaves behind. The code is [`core/knowledge`](../../core/knowledge/README.md), which sits below the server and above [file storage](storage.md) and the [model gateway](models.md). It is WP-KN-01, built one step at a time; so far it holds the tables and nothing fills them.

## Public interface

| Name | What it is |
| --- | --- |
| `Collection`, `Document`, `DocumentPage` | The three tables below |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, lowest first (master plan §7.5) |
| `DocumentState` | `scanning`, `parsing`, `parsed`, `failed` |
| `ReasonCode` | Why a document failed: `unreadable`, `timeout`, `page_limit`, `no_text`, `refused`, `scan_limit`, `no_ocr_model`, `ocr_refused`, `ocr_failed`, `ocr_too_large`, `ocr_cut`, `ocr_limit`, `retries_exhausted` |
| `ScanResult` | `clean`, `flagged`, `not_scanned`. A file that wasn't scanned is never shown as passed |
| `PageSource` | Where a page's text came from: `text` (read from the file), `pending` (no readable text, waiting for OCR), `ocr` |

## Tables

All three belong to one organisation and are under its [row-level security](database.md#row-level-security) (migration `0011`). Sessions, [organisation scoping](database.md#organisation-sessions) and commits are the caller's.

| Table | One row is | Holds |
| --- | --- | --- |
| `collections` | a named set of documents | name (unique in its organisation), description, owner (its creator), classification (`INTERNAL` unless set) |
| `documents` | one file in a collection | the stored file, its kind and SHA-256, its own classification (optional), state and why it failed, the scan's result, the reader and its version, page counts, the OCR model, the text's SHA-256, its job, who added and removed it and when |
| `document_pages` | one page of a document as read | number, size, source, text, and the text in positioned blocks (JSON), which chunking and provenance need |

- **Never deleted:** collections and documents, because [ledger](ledger.md) entries name them by id. The app role has no `DELETE` on them, and on SQLite, which has no roles, the triggers `collections_no_delete` and `documents_no_delete` refuse one. Removing a document will mark its row (`removed_at`) and delete its pages.
- **One live document per content.** The partial unique index `documents_live_content` allows one document with a given SHA-256 in a collection while it is neither removed nor `failed`. It has to be the database that refuses a second one: a [job key](jobs.md) only stops two unfinished jobs, and every upload is stored as a file of its own.
- **Classification is stored, not enforced.** A collection has a level and a document may set its own; where both are set the higher is meant to apply (master plan §7.5). Nothing reads either yet.
- **A foreign key doesn't check the organisation.** The code that adds a document, in the upload step, will find the collection in the organisation's session first, as [file storage](storage.md#keys-records-and-the-ledger) finds a file.

## What is not built yet

Nothing creates a row: there are no collection routes, no upload, no malware scan, no ingest jobs, no reading or parsing, no OCR, and no retry or removal. Chunking, embedding and indexing are WP-KN-02.

## Decisions

[ADR-0044](../adr/0044-file-storage-behind-one-interface.md) (the stored files a document points at). The record of ingest's own decisions is ADR-0049, which arrives with the collections step.

## Acceptance

`core/knowledge/tests/` (the tables' rules, on SQLite) and `apps/server/tests/test_migrate.py` (the same rules in the migrated database, and SQLite refusing a `DELETE`), both in `just test`; on PostgreSQL, `apps/server/tests/test_postgres.py` (forced row-level security, no `DELETE` on collections or documents, another organisation's rows out of reach, the duplicate index).
