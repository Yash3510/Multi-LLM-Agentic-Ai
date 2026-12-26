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

How 4CE keeps collections of documents and what reading them leaves behind. The code is [`core/knowledge`](../../core/knowledge/README.md), which sits below the server and above [file storage](storage.md) and the [model gateway](models.md). It is WP-KN-01, built one step at a time; so far collections can be created, listed and viewed, and nothing adds a document to one.

## Public interface

| Name | What it is |
| --- | --- |
| `Collection`, `Document`, `DocumentPage` | The three tables below |
| `create_collection`, `get_collection`, `collection_summary`, `list_collections` | [Collections](#collections), in the caller's organisation session |
| `CollectionSummary` | A collection with its owner's name, its parsed documents, those still being read and the latest reading |
| `may_manage` | Whether a person may add to and remove from a collection |
| `collection_name`, `collection_description` | The rules for both, giving the text as it is kept or `ValueError` |
| `CollectionNotFound`, `CollectionNameTaken`, `NotCollectionOwner` | The [errors](api.md#errors) a caller can act on |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, lowest first (master plan §7.5) |
| `DocumentState` | `scanning`, `parsing`, `parsed`, `failed` |
| `ReasonCode` | Why a document failed: `unreadable`, `timeout`, `page_limit`, `no_text`, `refused`, `scan_limit`, `no_ocr_model`, `ocr_refused`, `ocr_failed`, `ocr_too_large`, `ocr_cut`, `ocr_limit`, `retries_exhausted` |
| `ScanResult` | `clean`, `flagged`, `not_scanned`. A file that wasn't scanned is never shown as passed |
| `PageSource` | Where a page's text came from: `text` (read from the file), `pending` (no readable text, waiting for OCR), `ocr` |

## Collections

- **Any approved account creates one and owns it,** and every approved account reads all of its organisation's. The route's guard asks for the approval; the package takes the owner it is given ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)).
- **The owner or an Admin may manage it** (`may_manage`). There are no groups yet, and ownership can't be handed over.
- **A name** is 1 to 100 printable characters once trimmed, and unique in its organisation exactly as written. A description is up to 1,000, and may run over lines.
- **Creating takes the organisation's lock** ([database](database.md#organisation-sessions)), then looks for the name, then inserts, so of two calls with one name the second is told it is taken. A savepoint around the insert wouldn't do: on SQLite, one opened before any write is committed at its release, so a caller that rolled back would keep the collection.
- **It writes one entry,** `knowledge.collection.create`, with the collection's id and level, never its name ([ledger](ledger.md)).
- **The list is sorted in Python,** by name whatever its case, so SQLite and PostgreSQL agree.

## Tables

All three belong to one organisation and are under its [row-level security](database.md#row-level-security) (migration `0011`). Sessions, [organisation scoping](database.md#organisation-sessions) and commits are the caller's.

| Table | One row is | Holds |
| --- | --- | --- |
| `collections` | a named set of documents | name (unique in its organisation), description, owner (its creator), classification (`INTERNAL` unless set) |
| `documents` | one file in a collection | the stored file, its kind and SHA-256, its own classification (optional), state and why it failed, the scan's result, the reader and its version, page counts, the OCR model, the text's SHA-256, its job, who added and removed it and when |
| `document_pages` | one page of a document as read | number, size, source, text, and the text in positioned blocks (JSON), which chunking and provenance need |

- **Never deleted:** collections and documents, because [ledger](ledger.md) entries name them by id. The app role has no `DELETE` on them, and on SQLite, which has no roles, the triggers `collections_no_delete` and `documents_no_delete` refuse one. Removing a document will mark its row (`removed_at`) and delete its pages.
- **One live document per content.** The partial unique index `documents_live_content` allows one document with a given SHA-256 in a collection while it is neither removed nor `failed`. It has to be the database that refuses a second one: a [job key](jobs.md) only stops two unfinished jobs, and every upload is stored as a file of its own.
- **Classification is stored, not enforced.** A collection has a level and a document may set its own; where both are set the higher is meant to apply (master plan §7.5). Nothing enforces either yet; the collection routes return a collection's level.
- **A foreign key doesn't check the organisation.** The code that adds a document, in the upload step, will find the collection in the organisation's session first, as [file storage](storage.md#keys-records-and-the-ledger) finds a file.

## What is not built yet

Nothing adds a document: there is no upload, no malware scan, no ingest jobs, no reading or parsing, no OCR, and no retry or removal. Chunking, embedding and indexing are WP-KN-02.

## Decisions

[ADR-0049](../adr/0049-ingest-and-malware-scanning.md) (ingest, collections and who may change one, the scanner, OCR, the ledger types; proposed) and [ADR-0044](../adr/0044-file-storage-behind-one-interface.md) (the stored files a document points at).

## Acceptance

`core/knowledge/tests/` (the tables' rules and the collections, on SQLite), `apps/server/tests/test_knowledge.py` (the collection routes and their guards) and `apps/server/tests/test_migrate.py` (the same rules in the migrated database, and SQLite refusing a `DELETE`), all three in `just test`; on PostgreSQL, `apps/server/tests/test_postgres.py` (a collection created, refused a second time, listed and viewed as the app role, forced row-level security, no `DELETE` on collections or documents, another organisation's rows out of reach, the duplicate index).
