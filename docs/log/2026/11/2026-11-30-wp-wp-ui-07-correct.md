---
title: "apps/web: Correct in evidence review"
type: log
status: implemented
owner: R3
updated: 2026-11-30
date: 2026-11-30
branch: wp/WP-UI-07-correct
pr: null
work_package: WP-UI-07
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: Correct in evidence review

## What changed

- **Correcting in the contract** ([WP-UI-07, part 4](../../../architecture/frontend.md#wp-ui-07-part-4-correct)): an observation's `units`, the units of its parameter's dimension, and `read`, what the Reader read, kept once someone corrects it. `correctObservation(evidenceId, observationId, value, unit)` records the correction and who made it and when. It refuses an observation already verified. An empty value, a non-number where the parameter has units, or a unit outside its dimension is a `FieldError` naming the field. The fake's Ratio, Duration and Temperature list their units.
- **Correct in evidence review:** beside Verify, Correct opens a form under the row, filled with what was read: the value, and the unit from the parameter's units. A refusal shows on its field. A corrected row shows the right value, who corrected it and when, and what was read. The page asks the data source and loads the evidence again, and hands a refusal back to the form.
- **The verified line's glyph** stays on its first line when the line wraps, as a field's error icon does.

## Why

Step 3 of the plan's build order (web-screens.md, evidence review: "verify or correct each observation before rules use it"). The last of evidence review's four parts.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `errors.ts`, `index.ts`, `fake.ts`, `fake.test.ts` | correcting in the contract and the fake |
| `apps/web/src/lib/ui/components/EvidenceViewer.svelte`, `evidence-viewer.test.ts` | Correct, and what a corrected observation shows |
| `apps/web/src/routes/evidence/[evidenceId]/+page.svelte`, `e2e/evidence.spec.ts` | the page asks the data source; the browser test |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-07-verify` at `d6de708`). Tests first, each failing before its change:

- `fake.test.ts`, a correction keeping what was read, and each refusal with its field: failed (no `errors` module), then `src/lib/data/` 85 passed.
- `evidence-viewer.test.ts`, Correct opening with what was read and sending what was entered, a refusal on its field, and a corrected observation with what was read: 3 failed, then 13 passed.
- `e2e/evidence.spec.ts`, Correct showing a refusal on its field, then keeping what was read: failed with the page not passing a way to correct, then with the other evidence tests 12 passed on desktop and tablet.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `7b4809d`:

- `lint`: 237 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-07-verify`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1478 files, 0 errors, 0 warnings. `web-test`: 96 files, 605 tests; tools 16 tests. `web-e2e`: 40 passed.

**From the screenshots:** a correction's line wraps in the list's column, and the check glyph sat between its two lines. It sits on the first line now (`ef3d6bd`).

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- `value` and `unit` are what rules use, so after a correction they are the corrected ones; what was read moves to `read`. A correction fills `verified` like Verify does, so one record says who settled the observation and when.
- The unit is a choice from the parameter's units rather than free text, so the form can't send a unit outside the dimension; the fake still refuses one, for clients other than this page.
- A refusal is a `FieldError` naming its field, and the viewer, which owns the form, shows it there; the page doesn't catch it.
- Correct is offered only on an observation not yet verified, and the fake refuses a correction after one, so the first person to settle an observation is the one recorded.

## Known limits and follow-ups

- No conversion between units: a correction keeps the unit chosen.
- A value with units must be a plain decimal (`-12.5`); thousands separators and decimal commas are refused.
- Sealing an observation a released assessment used waits for the assessment (WP-UI-08).
- Everyone signed in sees Correct. Who may correct (the Author and the Reviewer) is the server's call.
- The fake writes no `observation.verified` ledger entry; the backend will (WP-LG-01).
- From the review of #14: the seven links built from a raw path with an id lose an id shaped like `(draft)` and fail on one with `[y]`. A separate fix waits for the owner's go.
