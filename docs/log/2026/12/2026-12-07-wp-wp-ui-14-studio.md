---
title: "apps/web: Pack Studio's home and draft workspace"
type: log
status: implemented
owner: R3
updated: 2026-12-07
date: 2026-12-07
branch: wp/WP-UI-14-studio
pr: null
work_package: WP-UI-14
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: Pack Studio's home and draft workspace

## What changed

- **Pack Studio's drafts in the contract** ([WP-UI-14, part 1](../../../architecture/frontend.md#wp-ui-14-part-1-pack-studios-home-and-draft-workspace)):
  - `StudioRule`: a rule, with a band rule's bands, each one's limit, verdict, clause and disposition;
  - `PackTest`: a value for a rule, the verdict it should get and the one it got;
  - `Draft`: the base version and hash, the rules, the tests and the changes against the base;
  - `StudioHome`: the packs the person may author, with their drafts.

  `listStudio()`, `startDraft(packId)` (refused without Pack Author) and `getDraft(packId)`.
- **The fake:**
  - Core's R2 and R3 get their bands as their limits read ("Up to 85 %"; "Up to 40 s, 5 s tolerance");
  - Core has six named tests, all passing at the signed limits, and its test count becomes those six;
  - a draft's tests rerun, and its changes are worked out against the base, each time it's read.
- **`/studio`:**
  - the packs to author, each with its signed version and draft (its base, changes and failing tests);
  - Start a draft from version N, or Continue the draft;
  - without Pack Author, the role needed.

  The pack registry links to it.
- **`/studio/[packId]`:**
  - tabs for Rules (a band rule read from its bands) and Tests;
  - the test panel docked beside them, each test with its verdict mark and whether it passes;
  - the changes against the base version, or "No changes yet".

## Why

Step 13 of the build order (web-screens.md, `/studio` and `/studio/[packId]`; demo step 6: "a limit changes, the pack's tests run, and the new version is signed into the ledger"), its first part. The owner agreed on 2026-12-07 to build Pack Studio v1 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | drafts in the contract and the fake |
| `apps/web/src/routes/studio/` (`+page.ts`, `+page.svelte`, `studio.test.ts`, `[packId]/` with its page and `workspace.test.ts`), `src/routes/packs/+page.svelte`, `e2e/studio.spec.ts` | the home, the workspace, the registry's link, their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-11-verify` at `3e0e4ad`). Tests first, each failing before its change:

- `fake.test.ts`, no packs and a refused draft without Pack Author; with it, a draft of Core equal to version 1.0.0 with R2's bands and six passing tests, listed on the home: failed (no `listStudio`), then `src/lib/data/` 112 passed.
- `studio.test.ts`, each pack's version and draft, starting a draft then opening it, and the role needed; `workspace.test.ts`, a band rule read from its bands, the test panel with a failing test named, the Tests tab and "No changes yet": failed (no pages), then with the registry's tests 13 passed; svelte-check 1556 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/studio.spec.ts`, Pack Author given in People, then the registry's Pack Studio starting a draft of Core with six of six tests passing: failed on the verification page's tip (`3e0e4ad`, no Pack Studio link), then with the packs' and users' tests 12 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- v1 edits band rules only, the demo's edit ("one limit in one rule"); the other types show as written.
- A band covers the values up to its limit, inclusive, and the last band the rest, so a test at the limit passes.
- The fake's Core has six named tests rather than an unnamed 24, so the count on the registry and the tests in the studio agree.
- The studio's home is reached from the pack registry rather than a shell destination: the shell's destinations are the plan's, and the studio is for Pack Authors.

## Known limits and follow-ups

- Editing a rule (part 2) and signing a version (part 3).
- The Vocabulary and Calculators tabs, adding and editing tests, and the pack's units registry.
- The Pack Approver's view of drafts waiting for a signature.
