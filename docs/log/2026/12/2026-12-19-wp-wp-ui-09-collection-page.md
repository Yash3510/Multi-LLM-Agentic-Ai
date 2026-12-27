---
title: "apps/web: a collection's page"
type: log
status: implemented
owner: R3
updated: 2026-12-19
date: 2026-12-19
branch: wp/WP-UI-09-collection-page
pr: null
work_package: WP-UI-09
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: a collection's page

## What changed

- **`/knowledge/[collectionId]`** ([WP-UI-09, part 3](../../../architecture/frontend.md#wp-ui-09-part-3-a-collections-page)): one collection, read-only for now.
  - The header: its name and description, then its owner, documents (with those still in ingest) and last ingest as label and value, with Back to Knowledge above.
  - Its documents as a table at default density: the name, the kind as the file card's type tag, the size and hash prefix as the file card writes them, the ingest state (a failed one in red, with the reason), when it was added and by whom.
  - The page watches the collection, so each state changes as ingest runs. It shows skeleton rows while it loads, the source's refusal if it doesn't load, "No documents yet", and "Collection not found" for an address the source doesn't know.
- **On `/knowledge`**, each collection's name opens it, and Create opens the new collection.
- **Docs:** frontend.md now numbers Knowledge in five parts: uploads are part 4, and part 5 removes the workspace's knowledge. Part 2's size now includes its log.

## Why

Step 9 of the build order, web-screens.md's `/knowledge/[collectionId]`: "upload documents into a collection and watch each one through ingest until it can be cited". The owner approved the plan on 2026-12-18 ("Yes to all") and asked for branches nearer 400 lines, so the collection's page and its uploads are two branches; this is the first. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/knowledge/[collectionId]/` (`+page.svelte`, `collection.test.ts`) | the page and its tests |
| `apps/web/src/routes/knowledge/` (`+page.svelte`, `knowledge.test.ts`), `apps/web/e2e/knowledge.spec.ts` | the names as links, Create opening the collection, and the tests |
| `docs/architecture/frontend.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 2 at `599aa8a1`. Tests first, with the tests at `648d01fb` and the page and the list's change set aside:

- `npx vitest run src/routes/knowledge`: the new suite failed, as `[collectionId]/+page.svelte` didn't exist to import; in the list's suite 2 failed (no link on the name; Create didn't open the collection) and 5 passed. With the code: 12 passed.
- `npx playwright test e2e/knowledge.spec.ts`: 4 failed (both tests, desktop and tablet): no link on Batch reports, and no move to the new collection. With the code: 4 passed.
- `npm run check`: svelte-check 1588 files, 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files.
- `uv run python tools/neutrality_check.py`: exit 0. A scan for key-like values in the changed files: nothing found.

**Part 2's tip, `599aa8a1`:** every recipe `just check` runs, run directly in a separate worktree: all 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1585 files, 0 errors, 0 warnings; Vitest 120 files, 756 tests passed; the web tools' tests 3 files, 21 passed; Playwright 103 passed. gitleaks wasn't run (not installed).

The full `just check` of this branch's tip is recorded in part 4's entry.

## Decisions

- **The page reads its id from its address and watches the collection itself,** with no load function, so a missing collection is a state of the page ("Collection not found") rather than an error page, and the watch keeps the states live.
- **A view that arrives after leaving is dropped,** so moving between two collections never shows the first one's documents under the second's name.
- **Sizes and hash prefixes as the file card writes them** (`fileSize`, eight hex digits), so part 4's cards and this table agree for the same document.
- **Create opens the new collection,** since adding its documents comes next; the list still takes it from the watch, first.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-3-a-collections-page) (part 3; the parts renumbered; part 2's size), [web screens](../../../architecture/web-screens.md) (built so far for both pages) and the [work log](../../README.md).

## Known limits and follow-ups

- No uploads yet: the upload area, file cards and the empty state's Upload are part 4.
- Classification is M2 (WP-UI-17); a document's own page is later (WP-UI-25).
- The branch is about 510 changed lines, above the 400 asked for; the page's styles are a third of it.
