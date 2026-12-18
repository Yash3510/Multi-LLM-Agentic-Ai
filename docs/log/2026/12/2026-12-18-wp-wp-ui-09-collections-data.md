---
title: "apps/web: collections and their ingest on the fake"
type: log
status: implemented
owner: R3
updated: 2026-12-18
date: 2026-12-18
branch: wp/WP-UI-09-collections-data
pr: null
work_package: WP-UI-09
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: collections and their ingest on the fake

## What changed

- **Collections in the data contract** ([WP-UI-09, part 1](../../../architecture/frontend.md#wp-ui-09-part-1-collections-and-their-ingest-on-the-fake)): `Collection`, `CollectionList`, `IngestState`, `CollectionDocument`, `UploadLimits`, `CollectionView` and `Upload`, and five calls: `listCollections`, `watchCollections`, `createCollection`, `watchCollection` and `uploadDocument`.
- **The fake serves them.**
  - Two stand-in collections: the batch reports the stored run cites, and the plant notes. Their documents' hashes are worked out from their stand-in text when the source starts.
  - An Admin or a collection's owner creates collections and uploads to them; everyone reads.
  - An upload is refused for a type or size outside the limits, or from a person who may not upload. One within them is hashed with SHA-256 and stored with a `file.write` entry. It then moves through ingest on the fake's clock, one change at a time: scanning, then parsing, then indexed, or failed with the reason.
  - The same content uploaded again into the same collection comes back as the document that holds it.
- **Watching** gives a view now, then again after each change, so a page can show each state as it comes.

## Why

Step 9 of the build order (web-screens.md): Knowledge, so people know what answers can draw on. The owner approved the plan on 2026-12-18 ("Yes to all"): `/knowledge` replaces the workspace's knowledge, and Knowledge stays in M1. The screens need this data before the server's ingest (WP-KN-01 to WP-KN-03) exists, so the fake serves it behind the same contract. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts` | the collection types and the five calls |
| `apps/web/src/lib/data/fake.ts` | the stand-ins, the limits, ingest on the fake's clock, watching; `sha256` also takes bytes |
| `apps/web/src/lib/data/fake.test.ts` | eight tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, in a fresh worktree off `4ce-core` at `3536a078`. Tests first:

- `npx vitest run src/lib/data/fake.test.ts -t "fake collections"` at `ae03ca19`: 8 failed, as `watchCollection` and the other calls didn't exist. With the fake's code: 8 passed.
- `npx vitest run src/lib/data`: 137 passed.
- `npm run check`: svelte-check 1581 files, 0 errors, 0 warnings. ESLint and Prettier clean on the changed files.
- `uv run python tools/neutrality_check.py`: it caught a sector word in a test file's name, now replaced; then exit 0. A scan for key-like values (64 hex digits and the like) in the changed files: nothing found.

The full `just check` of this branch's tip is recorded in part 2's entry, as the screens batch did; part 2 is stacked on this branch.

## Decisions

- **Watching rather than polling.** A page reads `watchCollections` or `watchCollection`: the view now, then again after each change. Each step of ingest is a change, so a card shows every state. The server may serve it from its live events (`core/live`) or by asking again.
- **The same content is recognised within a collection.** A failed document doesn't count, so uploading its content again reads it again.
- **The EICAR test file's marker** stands in for malware. Only its middle part is written in the source, so no scanner on a developer's machine takes the source file for the test file.
- **No ledger entry for a new collection** on the fake: the ledger defines no type for it. `file.write` is the file store's own.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-1-collections-and-their-ingest-on-the-fake) (part 1), the [web data contract](../../../architecture/web-data-contract.md#collections) (the calls and a Collections section) and the [work log](../../README.md).

## Known limits and follow-ups

- Creating a collection writes no ledger entry on the fake; WP-KN-01 names its type.
- The limits (types, 50 MB) are stand-ins until the server sets them.
- A document can't be deleted or read again; neither is in M1's plan for this screen.
- About 560 changed lines with tests and docs, over the 400-line guide: the calls, the ingest steps and their tests make one unit.
