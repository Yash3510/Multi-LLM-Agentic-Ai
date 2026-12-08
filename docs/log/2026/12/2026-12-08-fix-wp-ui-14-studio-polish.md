---
title: "apps/web: Pack Studio's test results, empty limits and the way back"
type: log
status: implemented
owner: R3
updated: 2026-12-08
date: 2026-12-08
branch: fix/WP-UI-14-studio-polish
pr: null
work_package: WP-UI-14
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: Pack Studio's test results, empty limits and the way back

## What changed

- **Test results read outcome first** ([the fix](../../../architecture/frontend.md#fix-pack-studios-test-results-empty-limits-and-the-way-back)): in the workspace's and the rule editor's tests panels, each result reads "Passes: expected Fail, got" then the verdict mark, and the same for a failing one. Before, a passing test whose expected verdict is Fail showed a red "Fail" mark followed by "Passes".
- **An empty limit shows a dash** in the workspace's rules, as the rest of the app shows a missing value.
- **After signing, the way back is to Pack Studio:** the sign page's "Back to the draft" led to a draft that had just closed.
- **Pack Studio's parts 1 to 3 check results** are recorded in part 3's entry.

## Why

Found by looking at Pack Studio's screens on the dev server while checking the pitch demo (step 15). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/studio/[packId]/` (`+page.svelte`, `workspace.test.ts`, `rules/[ruleId]/+page.svelte`, `rule.test.ts`, `sign/+page.svelte`, `sign.test.ts`), `e2e/studio.spec.ts` | the three fixes and their tests |
| `docs/architecture/frontend.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-07-wp-wp-ui-14-sign.md` | the docs, and Pack Studio's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/ADR-0035-pitch-demo` at `1f99f7a`). Tests first, each failing before its change:

- `workspace.test.ts`, a failing and a passing result each read outcome first, and an empty limit as a dash; `rule.test.ts`, a passing result whose verdict is Fail; `sign.test.ts`, the link back to Pack Studio once signed: failed (the old wording, an empty cell, no such link), then 14 passed; svelte-check 1569 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/studio.spec.ts`, the failing tests' new wording: failed on the pitch demo's tip (`1f99f7a`), then with the pitch demo's steps 20 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The outcome comes first and the verdict mark last, so the mark's colour reads as what the rule gave, not as the test's result.
- The fix is its own branch so the pitch demo's branch stays a test-only change.

## Known limits and follow-ups

- None new.
