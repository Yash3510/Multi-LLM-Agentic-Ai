---
title: "apps/web: the workspace loses its knowledge"
type: log
status: implemented
owner: R3
updated: 2026-12-19
date: 2026-12-19
branch: wp/WP-UI-09-remove-workspace-knowledge
pr: null
work_package: WP-UI-09
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the workspace loses its knowledge

## What changed

- **The workspace's old knowledge addresses go to `/knowledge`** ([WP-UI-09, part 5](../../../architecture/frontend.md#wp-ui-09-part-5-the-workspace-loses-its-knowledge)): `/workspace/knowledge`, `/workspace/knowledge/create` and `/workspace/knowledge/[id]`.
- **The workspace has four tabs:** Models, Prompts, Skills and Tools. `workspaceCounts()` no longer counts knowledge bases.
- **The model editor's Knowledge picker lists the collections,** by name and description, and the admin access preview names them as the knowledge a person can reach.
- **Removed:**
  - from `types.ts`, the knowledge base types (`KnowledgeBase`, `KnowledgeDocument`, `KnowledgeFolder`, `ContentQuery`) and their fourteen calls, from `listKnowledge` to `resetKnowledge`, with the fake's bases, folders and documents;
  - the components only they used: `KnowledgeList`, `KnowledgeRow`, `KnowledgeDetail`, `ContentRow`, `CreateKnowledgeDialog`, `NewDirectoryDialog`, `TextComposer` and `AccessPanel`;
  - `lib/ui/knowledge.ts` down to `fileSize`, which the file card and a collection's documents table use.
- **Kept:** the groups' Knowledge permission switches, which an admin sets for the server's knowledge.

## Why

The owner's decision of 2026-12-18, plan (a) for Knowledge: "Remove /workspace/knowledge; old URLs redirect to /knowledge" ("Yes to all"). The owner's conditions put each removal on its own branch. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/workspace/` (`+layout.svelte`, `[tab]/`) | the redirects; no Knowledge tab, list, page or create dialog; the model editor's collections |
| `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`) | the knowledge base calls removed; counts and the access preview without them |
| `apps/web/src/lib/ui/components/` (`WorkspaceTabs.svelte`, `workspace.test.ts`, eight components and three test files removed) | four tabs |
| `apps/web/src/lib/ui/` (`knowledge.ts`, `knowledge.test.ts`) | `fileSize` alone |
| `apps/web/e2e/knowledge.spec.ts` | the browser tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 4 at `8f7f8145`. Tests first, with the tests at `57547ad5` and part 4's code:

- `npx vitest run src/lib/ui/components/workspace.test.ts src/lib/data/fake.test.ts`: 3 failed (the tab row's four tabs, the counts without knowledge bases, the access preview naming the collections) and 103 passed. With the code, the whole suite: 118 files, 742 tests passed.
- `npx playwright test e2e/knowledge.spec.ts`: 4 failed (the two new tests, desktop and tablet) and 6 passed. With the code, run with `e2e/icons.spec.ts`, which opens `/workspace/models`: 14 passed (17.6s).
- `npm run check`: svelte-check 1577 files, 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files.
- `uv run python tools/neutrality_check.py`: exit 0. A scan for key-like values in the changed files: nothing found.

**Part 4's tip, `8f7f8145`:** every recipe `just check` runs, run directly in a separate worktree: all 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1588 files, 0 errors, 0 warnings; Vitest 121 files, 768 tests passed; the web tools' tests 3 files, 21 passed; Playwright 107 passed (2.0m). gitleaks wasn't run (not installed).

The full `just check` of this branch's tip is recorded in the entry for WP-SK-05, part 1.

## Decisions

- **A redirect in each route's load,** before anything is read, so an old bookmark or link lands on Knowledge, never on a 404 or an empty workspace page.
- **Components only the old screens used go too,** so no dead code is left for a later reader to wonder about. The icons they drew stay: the icon set is generated and shared.
- **The groups' Knowledge permission switches stay:** they are an admin setting the server enforces, not part of the workspace screens.
- **Tests of removed code go with it** (the three knowledge component suites, eight fake tests and the three knowledge-row text tests). This isn't a check weakened: what they tested no longer exists, and every test of what remains still runs.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-5-the-workspace-loses-its-knowledge) (part 5), the [web data contract](../../../architecture/web-data-contract.md) (the knowledge base calls removed, the picker's collections), [web screens](../../../architecture/web-screens.md) (built so far), the [design system](../../../architecture/design-system.md) (the file card's size) and the [work log](../../README.md).

## Known limits and follow-ups

- The workspace's Skills tab stays until WP-SK-05 replaces it with `/admin/skills`.
- A model saved with a knowledge base's id from before has nothing to match in the picker; the fake keeps no saved models across reloads, so there are none.
