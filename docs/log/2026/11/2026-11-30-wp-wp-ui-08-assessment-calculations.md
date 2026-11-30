---
title: "apps/web: the assessment's calculations and authority result"
type: log
status: implemented
owner: R3
updated: 2026-11-30
date: 2026-11-30
branch: wp/WP-UI-08-assessment-calculations
pr: null
work_package: WP-UI-08
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the assessment's calculations and authority result

## What changed

- **In the contract** ([WP-UI-08, part 2](../../../architecture/frontend.md#wp-ui-08-part-2-calculations-and-the-authority-result)), an `Assessment` gains:
  - its `Calculation`s: inputs with units, each step as written, the output, and the workbook they are in;
  - its `AuthorityResult`: the value judged, the matrix row that matched, its clause and the role it requires.

  The fake's stored run has two calculations and an authority result.
- **On the assessment:**
  - under the verdicts, each calculation shows its inputs, its steps in order, its output and its workbook;
  - the authority result shows the value, the row that matched, the clause and the role that must decide;
  - Verdicts, Calculations and Authority result are labelled as on the audit sheet.
- **Evidence review:** after Cancel or a saved correction, focus goes back to that observation's row (review of WP-UI-07, part 4).

## Why

Step 3 of the plan's build order (web-screens.md, the assessment: "every calculation step with units" and "an `authority` result as its own block"). The last part of step 3. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | calculations and the authority result in the contract and the fake |
| `apps/web/src/routes/runs/[runId]/assessment/` (`+page.svelte`, `assessment.test.ts`), `e2e/assessment.spec.ts` | the assessment's new sections, the tests |
| `apps/web/src/lib/ui/components/EvidenceViewer.svelte`, `evidence-viewer.test.ts` | focus back to the row after a correction closes |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `fix/WP-UI-07-id-links` at `526a8fb`). Tests first, each failing before its change:

- `fake.test.ts`, the stored run's calculations with their steps and its authority result: failed (no calculations), then `src/lib/data/` 87 passed.
- `assessment.test.ts`, a calculation step by step with units, and the authority result: failed (no such region), then 5 passed.
- `e2e/assessment.spec.ts`, the stored run's calculations and authority result: failed against the page before this change, then with part 1's test 4 passed on desktop and tablet.
- `evidence-viewer.test.ts`, focus back to the row after Cancel and after Save: failed, then 14 passed; the evidence browser tests, 12 passed.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `e5f3399`:

- `lint`: 241 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base fix/WP-UI-07-id-links`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1484 files, 0 errors, 0 warnings. `web-test`: 97 files, 615 tests; tools 16 tests. `web-e2e`: 44 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Each calculation and the authority result is a `section` named by its heading, so they read as regions and the tests find them by name.
- The fake's calculations name no workbook: its receipt lists none, and inventing one would show a deliverable that doesn't exist. The page shows the workbook when an assessment names it.

## Known limits and follow-ups

- The workbook can't be opened: deliverables can't be opened yet anywhere.
- In tier 3 a NO DATA verdict should be marked as blocking release (§7.4); the fake has no tiers yet.
- The fake's authority result judges a batch size the evidence doesn't hold; a run's case record would.
- No loading, error, live or sealed states yet.
