---
title: "apps/web: the case page"
type: log
status: implemented
owner: R3
updated: 2026-12-01
date: 2026-12-01
branch: wp/WP-UI-01-case-page
pr: null
work_package: WP-UI-01
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the case page

## What changed

- **A case in the contract** ([WP-UI-01, part 3](../../../architecture/frontend.md#wp-ui-01-part-3-the-case-page)): `Case` and `CaseEvent`. A case has its attributes, its timeline newest first (evidence added, runs, verdicts and approvals, each pointing at its run or evidence), its evidence with pages and observations read, and its runs. `getCase(id)` gives one, or none. The fake's `CASE-0142` holds the stored run and its evidence; the other two cases have none yet.
- **`/cases/[caseId]`:** the subject's identifier, type, pack and attributes; its history with the `case-history` glyph, each entry opening its run or evidence; tabs for Evidence (each opening its review) and Runs (each opening the run view); an empty state for a case with no evidence. The case list's identifiers open their case.
- **The fake agrees with itself** (`6e83494`):
  - the assessment's rules are R2 to R7, as the stored chat's answer and the fake's header have them, so R2 is the Ratio rule with its 85 % limit;
  - the cases' activity and the seeded verification follow the stored run's clock instead of fixed dates in October.

## Why

Step 7 of the build order (web-screens.md, `/cases/[caseId]`: "a `<Subject>`'s history in one place"). Building the timeline showed that the fake named R2 two ways and dated the case away from its own run. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | a case in the contract and the fake; the fake's rules and times |
| `apps/web/src/routes/cases/` (`+page.svelte`, `cases.test.ts`, `[caseId]/` with `+page.ts`, `+page.svelte`, `case.test.ts`), `e2e/cases.spec.ts`, `e2e/assessment.spec.ts` | the case page, the list's links, the tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-01-cases` at `23200c3`). Tests first, each failing before its change:

- `fake.test.ts`, the assessment's rules as R2 to R7 and the margin against 85 %: 2 failed, then passed; a case with its timeline newest first, evidence and runs: failed (no `getCase`), then `src/lib/data/` 89 passed.
- `case.test.ts`, the header, the history with its links, each tab's links, and the empty state: failed (no page); `cases.test.ts`, each identifier opening its case: failed. Then 6 passed.
- `e2e/cases.spec.ts`, from the list to `CASE-0142` and from its Runs tab to the run view: failed against the list before this change, then with the run view's tests 12 passed on desktop and tablet; the assessment's and evidence's browser tests, 18 passed after the rules' renumbering.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `a00dec3`. The run paused part-way while the machine's processes were held and finished when they resumed:

- `lint`: 243 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-01-cases`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1495 files, 0 errors, 0 warnings. `web-test`: 99 files, 623 tests; tools 16 tests. `web-e2e`: 48 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The case's evidence entry is derived from the fake's evidence (its pages and observations), so the two can't drift.
- The timeline's links are built from the ids each entry carries (`runId`, `evidenceId`), encoded, rather than carried as addresses.
- The browser test opens the run from the Runs tab's panel: the history's "Asked: …" entry links to the same run.

## Known limits and follow-ups

- The Observations and Deliverables tabs come in part 4.
- No classification banner (not built yet), "Add evidence" with camera capture, or compact rails in the Runs tab.
- `CASE-0143` is marked awaiting sign-off in the list, but the fake gives it no run.
- No loading, error, live or sealed states yet.
