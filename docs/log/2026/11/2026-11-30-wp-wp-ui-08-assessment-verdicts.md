---
title: "apps/web: the assessment's verdicts"
type: log
status: implemented
owner: R3
updated: 2026-11-30
date: 2026-11-30
branch: wp/WP-UI-08-assessment-verdicts
pr: null
work_package: WP-UI-08
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the assessment's verdicts

## What changed

- **The assessment in the contract** ([WP-UI-08, part 1](../../../architecture/frontend.md#wp-ui-08-part-1-the-assessments-verdicts)): `Assessment` (the pack the rules came from, with its hash) and `RuleVerdict` (rule id and type, parameter, the value and unit it used and the observation it came from, the limits, the verdict, the clause, the disposition, and the rule as written). `getAssessment(runId)` gives none for a run no rules applied to. The fake's stored run is judged over its evidence in neutral rules: PASS, REVIEW and NO DATA among five verdicts.
- **`/runs/[runId]/assessment`:** the verdicts as a compact table, with the verdict's `StatusMark`, each value linking to its evidence box (`?box=`), and the pack once above the table. A row opens to its rule as written. A run no rules applied to says so, with a link back to the run.
- **The run view's Analyst stage** links to the assessment.

## Why

Step 3 of the plan's build order (web-screens.md, the assessment: "show how the rules decided ... The model never issues a verdict"). The first of the assessment's two parts. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the assessment in the contract and the fake |
| `apps/web/src/routes/runs/[runId]/assessment/` (`+page.ts`, `+page.svelte`, `assessment.test.ts`), `src/routes/runs/[runId]/+page.svelte`, `e2e/assessment.spec.ts` | the page, the link from the run view, the tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-07-correct` at `523142c`). Tests first, each failing before its change:

- `fake.test.ts`, the stored run's assessment verdict by verdict, and none for a run without rules: failed (no `getAssessment`), then `src/lib/data/` 86 passed.
- `assessment.test.ts`, each verdict with its value, limits, clause and pack, a row opening to its rule, and a run with no rules: failed (no page), then 3 passed.
- `e2e/assessment.spec.ts`, from the stored run's Analyst stage to its assessment and from a value to its evidence box: failed with the run view not linking to the assessment, then with the run view's tests 10 passed on desktop and tablet.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `7147210`:

- `lint`: 239 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-07-correct`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1484 files, 0 errors, 0 warnings. `web-test`: 97 files, 609 tests; tools 16 tests. `web-e2e`: 42 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The pack shows once above the table rather than on every row: an assessment's verdicts come from one pack in the contract today. A per-row pack waits for an assessment that uses two.
- The verdicts keep the Rule Engine's words (`PASS`, `NO DATA`) in the contract; the page maps them to `StatusMark`'s.
- A row's toggle keeps one name, "Rule R2 as written", and says whether it is open with `aria-expanded`.

## Known limits and follow-ups

- Calculations and the authority result come in part 2.
- In tier 3 a NO DATA verdict should be marked as blocking release (§7.4); the fake has no tiers yet.
- The empty state can't say the run's task type: runs don't carry one in the contract yet.
- No loading, error (a value refused for a wrong dimension, a pack that fails to load), live or sealed states yet.
- A correction made in evidence review doesn't change the fake's assessment; the backend would assess again.
