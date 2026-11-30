---
title: "apps/web: the case list"
type: log
status: implemented
owner: R3
updated: 2026-11-30
date: 2026-11-30
branch: wp/WP-UI-01-cases
pr: null
work_package: WP-UI-01
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the case list

## What changed

- **The case list in the contract** ([WP-UI-01, part 2](../../../architecture/frontend.md#wp-ui-01-part-2-the-case-list)): `CaseList` (the pack's word for its subject) and `CaseSummary` (id, identifier, subject type, pack, latest verdict, whether it awaits sign-off, last activity). `listCases()` gives them, newest activity first. The fake has three cases, among them the stored run's.
- **`/cases`:** the cases as a table at default density, a filter for those awaiting sign-off, and an empty state, in the pack's word. The shell gets a Cases destination.
- **One map for verdicts:** `StatusMark`'s `RULE_VERDICTS` takes the Rule Engine's words to their marks; the assessment uses it too.

## Why

Step 4 of the plan's build order (web-screens.md, `/cases`: "find a `<Subject>` and its case"). The first of step 4's two parts. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the case list in the contract and the fake |
| `apps/web/src/routes/cases/` (`+page.ts`, `+page.svelte`, `cases.test.ts`), `e2e/cases.spec.ts` | the page and its tests |
| `apps/web/src/lib/ui/components/AppShell.svelte`, `StatusMark.svelte`, `src/routes/runs/[runId]/assessment/+page.svelte` | the Cases destination; the verdict map in one place |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-08-assessment-calculations` at `46eff2e`). Tests first, each failing before its change:

- `fake.test.ts`, the cases newest first in the pack's word: failed (no `listCases`), then `src/lib/data/` 88 passed.
- `cases.test.ts`, each case's columns, the filter, and the empty state: failed (no page), then 3 passed; with the assessment's tests, 8 passed.
- `e2e/cases.spec.ts`, the shell's Cases to the list and the filter: failed without the destination, then with the assessment's tests 6 passed on desktop and tablet.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `14d4ce4`:

- `lint`: 242 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-08-assessment-calculations`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1490 files, 0 errors, 0 warnings. `web-test`: 98 files, 619 tests; tools 16 tests. `web-e2e`: 46 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Identifiers are plain text in this part: the case page arrives in part 3, and a link to a route that doesn't exist yet would not type-check.
- Only the sign-off filter: with one pack and one subject type in the fake, chips by pack and type would each have one choice.
- The shell's destination says "Cases" outright: the shell doesn't load the pack's word, which the pack switcher (M2) will bring.

## Known limits and follow-ups

- The case page and links to it (part 3).
- No "New `<Subject>`" dialog yet: it needs the pack's subject schema in the contract.
- No loading or error states yet.
