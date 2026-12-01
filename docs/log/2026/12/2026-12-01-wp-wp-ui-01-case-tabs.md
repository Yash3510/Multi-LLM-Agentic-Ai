---
title: "apps/web: the case's observations and deliverables"
type: log
status: implemented
owner: R3
updated: 2026-12-01
date: 2026-12-01
branch: wp/WP-UI-01-case-tabs
pr: null
work_package: WP-UI-01
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the case's observations and deliverables

## What changed

- **In the contract** ([WP-UI-01, part 4](../../../architecture/frontend.md#wp-ui-01-part-4-the-cases-observations-and-deliverables)), a `Case` gains:
  - its `CaseObservation`s: the evidence and box each was read from, the parameter, value and unit, and the rule and verdict on it;
  - its deliverables, as `FileInfo`.

  The fake's `CASE-0142` joins its evidence's observations with the stored run's verdicts and takes the receipt's deliverable, now one constant for both.
- **The case page:** an Observations tab, a compact table where each value opens its evidence box, an observation no rule judged says so; a Deliverables tab, the file cards.

## Why

Step 7 of the build order (web-screens.md, `/cases/[caseId]`: "tabs: Evidence, Observations, Runs, Deliverables"), its last part. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | a case's observations and deliverables in the contract and the fake |
| `apps/web/src/routes/cases/[caseId]/` (`+page.svelte`, `case.test.ts`), `e2e/cases.spec.ts` | the two tabs and their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-01-case-page` at `92639cb`). Tests first, each failing before its change:

- `fake.test.ts`, `CASE-0142`'s observations with the rule and verdict on each, and its deliverable: failed (no observations), then with the cases' tests 96 passed.
- `case.test.ts`, both tabs with their links and cards: failed (no Observations tab), then 7 passed.
- `e2e/cases.spec.ts`, from the Observations tab to an evidence box: failed against the page before this change, then with the evidence tests 18 passed on desktop and tablet.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `931d4e8`, in a separate checkout set up as a fresh clone is (`uv sync --all-packages --locked`, `npm ci`):

- `lint`: 244 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-01-case-page`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1495 files, 0 errors, 0 warnings. `web-test`: 99 files, 625 tests; tools 16 tests. `web-e2e`: 50 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The observations are joined in the fake from what it already holds, so the case, the evidence review and the assessment can't disagree.
- Deliverables are file cards, not revision cards: the fake has one version of each, so there is no diff to show.

## Known limits and follow-ups

- Revision cards with each version's diff, once deliverables have versions.
- A deliverable can't be opened yet anywhere.
