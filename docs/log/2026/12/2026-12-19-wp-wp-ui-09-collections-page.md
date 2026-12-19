---
title: "apps/web: the collections page"
type: log
status: implemented
owner: R3
updated: 2026-12-19
date: 2026-12-19
branch: wp/WP-UI-09-collections-page
pr: null
work_package: WP-UI-09
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the collections page

## What changed

- **`/knowledge`** ([WP-UI-09, part 2](../../../architecture/frontend.md#wp-ui-09-part-2-the-collections-page)): the collections a person may read, as a table at default density.
  - The columns are the name with the `database` glyph, the documents (with those still in ingest after the count), the last ingest as an age ("Not yet" before any), and the owner.
  - The page watches the list, so it draws at once with skeleton rows, keeps counts live while ingest runs, and shows the source's refusal if the list doesn't load.
- **New collection**, for an Admin or a collection's owner: a small dialog of a name and a description. A refused name shows on its field.
- **The empty state:** "No collections yet", with New collection as its one action for those who may create one.
- **The shell's Knowledge destination**, after Approvals as web-screens.md lists the navigation.
- **Docs:** web-screens.md records the owner's answer to its open question 9: Knowledge stays in M1. Whether today's demo script uses it is marked unverified, as the script isn't in the repository.

## Why

Step 9 of the build order, web-screens.md's `/knowledge`: "the document collections a person may see, so they know what answers can draw on". The owner approved the plan on 2026-12-18 ("Yes to all"). Part 1 put the data on the fake; this branch is the page. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/knowledge/` (`+page.svelte`, `knowledge.test.ts`) | the page and its tests |
| `apps/web/src/lib/ui/components/AppShell.svelte`, `apps/web/e2e/knowledge.spec.ts` | the shell's destination and the browser test |
| `docs/architecture/frontend.md`, `web-screens.md`, `design-system.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 1 at `a70bf14d`. Tests first:

- `npx vitest run src/routes/knowledge` at `010df060`: the suite failed, as `./+page.svelte` didn't exist to import. With the page: 6 passed.
- `npx playwright test e2e/knowledge.spec.ts` at `010df060`: 2 failed (desktop and tablet), each waiting 30 seconds for the shell's Knowledge link. At `dafb88df`: 2 passed.
- `npm run check`: svelte-check 1585 files, 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files.
- `uv run python tools/neutrality_check.py`: exit 0. A scan for key-like values in the changed files: nothing found.

**Part 1's tip, `a70bf14d`:** every recipe `just check` runs, run directly (`just` isn't installed here), in a separate worktree: all 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1581 files, 0 errors, 0 warnings; Vitest 119 files, 750 tests passed; the web tools' tests 3 files, 21 passed; Playwright 101 passed. gitleaks wasn't run (not installed).

The full `just check` of this branch's tip is recorded in part 3's entry.

## Decisions

- **The page watches the list** rather than loading it once, so a count changes as ingest runs (web-screens.md's live state) with no polling on the page.
- **The `database` glyph** for collections and the Knowledge destination: the design system names no glyph for knowledge, and `database` is already in the icon registry, so no icon is added.
- **The dialog closes and the list takes the new collection from the watch.** Opening the new collection comes with part 3, which builds its page.
- **The name isn't a link yet:** the collection's page is part 3.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-2-the-collections-page) (part 2), [web screens](../../../architecture/web-screens.md) (built so far; open question 9 decided), the [design system](../../../architecture/design-system.md) (the collections list; the `database` glyph) and the [work log](../../README.md).

## Known limits and follow-ups

- Each collection's name opens nothing until part 3.
- Classification is M2 (WP-UI-17).
- Whether today's demo script uses Knowledge is unverified.
