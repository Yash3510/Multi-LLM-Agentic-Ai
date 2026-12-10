---
title: "apps/web: the approval queue names each run's pack"
type: log
status: implemented
owner: R3
updated: 2026-12-09
date: 2026-12-09
branch: fix/WP-UI-10-approval-queue-pack
pr: null
work_package: WP-UI-10
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the approval queue names each run's pack

## What changed

- **The approval queue names the pack a run was asked under** ([the fix](../../../architecture/frontend.md#fix-the-approval-queue-names-each-runs-pack)). The fake keeps the working pack's name and version on a run when its question is asked, and the queue's Pack column names that pack. Before, it named Core@1.0.0 for every run. A run asked under Batch checks now reads Batch checks@0.3.0, and still does after the working pack changes back.
- **The pitch demo's step 3 checks it:** the work waiting for the 4CE Administrator reads Batch checks@0.3.0.
- **The data contract** says the pack is the one the run was asked under.

## Why

Seen while checking the demo's second person ([its entry](2026-12-08-wp-adr-0035-pitch-demo-second-person.md), known limits): in step 3, the queue named Core@1.0.0 for a run asked under Batch checks, because the fake's queue always named the core pack. The owner asked for the fix on 2026-12-09 ("Yes, fix it"). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/fake.ts` | a run keeps the pack it was asked under, and the queue names it |
| `apps/web/src/lib/data/fake.test.ts`, `apps/web/e2e/pitch-demo.spec.ts` | the queue's new test, and step 3's check of the Pack column |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/ADR-0035-pitch-demo-second-person` at `d348857c`). Tests first, each failing before the change:

- `fake.test.ts`, one run asked under Core and one under Batch checks, read after switching back to Core: failed (the Batch checks run named Core 1.0.0), then `npx vitest run src/lib/data/`: 125 passed. ESLint and Prettier clean on the changed files.
- `e2e/pitch-demo.spec.ts`, step 3's waiting work reading Batch checks@0.3.0: failed against the fake at `d348857c` (the row read "Is the ratio within the limit? Core@1.0.0…"), then passed on desktop and tablet.
- In the browser, on the demo build's dev server at 1280 × 800: with Batch checks activated and made the working pack, the question asked in CASE-0143's chat reached the gate, and the queue read Batch checks@0.3.0; with Core made the working pack again, it still did. No console errors.
- `just check`, each recipe run directly on `d5ccf072`, as `just` isn't installed here, with the Mac kept awake (`caffeinate -i`): all 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `d348857c`), the SBOM, the licence gate, the import scan and the bundle check; pytest 807 passed (97 deselected); the web lint and the design lint; svelte-check 1575 files, 0 errors, 0 warnings; Vitest 730 passed, and the tools' 21; Playwright 100 passed on desktop and tablet.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The run keeps its pack from the moment it's asked, so the queue goes on naming it after the working pack changes; the server will know a run's pack from the run's own record.
- The stored chats' finished runs used Core. They never wait in the queue, and the queue falls back to Core for a run without a pack.
- Step 3's browser test checks the Pack column, where the wrong pack was seen.

## Known limits and follow-ups

- A run's receipt, and so its Sign-off details and evidence pack, still name Core 1.0.0 whichever pack it was asked under: every scripted run closes with the stored run's receipt (`closing()` in `fake.ts`). Not changed here.
- As designed ([design system](../../../architecture/design-system.md), the approval queue), "Who decides" names the gate role in the working pack's words: with Core the working pack again, the Batch checks run's role reads Reviewer, not Release reviewer. Now that a run knows its pack, the role could be named in that pack's words; that's a design question for the owner.
