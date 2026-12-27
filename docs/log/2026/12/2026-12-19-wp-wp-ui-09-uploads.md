---
title: "apps/web: uploads into a collection"
type: log
status: implemented
owner: R3
updated: 2026-12-19
date: 2026-12-19
branch: wp/WP-UI-09-uploads
pr: null
work_package: WP-UI-09
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: uploads into a collection

## What changed

- **The upload area on `/knowledge/[collectionId]`** ([WP-UI-09, part 4](../../../architecture/frontend.md#wp-ui-09-part-4-uploads-and-their-file-cards)), for the collection's owner or an Admin: a dashed box that takes dropped files, with Upload opening the file picker for several files at once, and what a collection takes, from the source's limits. With no documents it holds the empty state, Upload its one action.
- **A file card per file sent**, newest first, in a list that screen readers follow politely:
  - Uploading…, then its document's state as the collection's watch reports it (Scanning…, Reading…, Indexed), with the hash prefix once known.
  - A refusal (kind, size, permission) or a failed ingest (the malware scan's flag, a file that can't be read) says why on its card.
  - Content the collection already holds is recognised by its hash: "Already here as" the document that holds it.
- **`FileCard`** takes an optional note after its state, and leaves the hash out until it is known.

## Why

Step 9 of the build order, the second half of web-screens.md's `/knowledge/[collectionId]`: "upload documents into a collection and watch each one through ingest until it can be cited". The owner approved the plan on 2026-12-18 ("Yes to all"). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/knowledge/[collectionId]/` (`+page.svelte`, `collection.test.ts`) | the upload area, the cards, and their tests |
| `apps/web/src/lib/ui/components/` (`FileCard.svelte`, `file-card.test.ts`) | the note, and no hash until it is known |
| `apps/web/e2e/knowledge.spec.ts` | the browser test |
| `docs/architecture/frontend.md`, `web-screens.md`, `design-system.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 3 at `4e007a89`. Tests first, with the tests at `235a725e` and part 3's page and `FileCard` swapped in:

- `npx vitest run src/routes/knowledge/ file-card`: 5 failed (four of the upload tests, and the file card's note) and 15 passed. "Offers Upload only to the collection's owner or an Admin" passes without the change too, as part 3's page has no Upload for anyone. With the code: 20 passed.
- `npx playwright test e2e/knowledge.spec.ts`: 2 failed (the upload test, desktop and tablet, waiting for the label "Documents to upload") and 4 passed. With the code: 6 passed (21.3s).
- `npm run check`: svelte-check 1588 files, 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files.
- `uv run python tools/neutrality_check.py`: exit 0. A scan for key-like values in the changed files: nothing found.

**Part 3's tip, `4e007a89`:** every recipe `just check` runs, run directly in a separate worktree: all 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1588 files, 0 errors, 0 warnings; Vitest 121 files, 762 tests passed; the web tools' tests 3 files, 21 passed; Playwright 105 passed (2.1m). gitleaks wasn't run (not installed).

The full `just check` of this branch's tip is recorded in part 5's entry.

## Decisions

- **The card follows the collection's watch,** matching its document by id, so the card and the table can't disagree, and no second watch is opened per file.
- **The empty state lives in the upload area,** so an empty collection has one Upload, not two.
- **A refusal is "Failed" with the source's reason,** as web-screens.md puts both kinds of error on the card.
- **The file picker is a hidden input with a label,** as the Functions list's is, so Upload is the one control a keyboard reaches.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-4-uploads-and-their-file-cards) (part 4), [web screens](../../../architecture/web-screens.md) (built so far), the [design system](../../../architecture/design-system.md) (the file card's note, the upload area) and the [work log](../../README.md).

## Known limits and follow-ups

- The fake takes a file at once, so there is no progress within one large file; the server's upload (WP-KN-01) brings that.
- No cancelling an upload and no removing a document yet.
- Classification is M2 (WP-UI-17).
