---
title: "apps/web: the rule editor"
type: log
status: implemented
owner: R3
updated: 2026-12-07
date: 2026-12-07
branch: wp/WP-UI-14-rule-editor
pr: null
work_package: WP-UI-14
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the rule editor

## What changed

- **A band's limit changes in the contract** ([WP-UI-14, part 2](../../../architecture/frontend.md#wp-ui-14-part-2-the-rule-editor)): `setBandLimit(packId, ruleId, band, upTo)` gives back the draft, its tests rerun and the change recorded against the base. A limit has to sit between its neighbours', so the bands never overlap or leave a gap; one that doesn't, or isn't a number, is refused as a `FieldError` on the limit. A rule that isn't a band rule, and the last band, which has no limit, are refused too.
- **`/studio/[packId]/rules/[ruleId]`:**
  - the rule's parameter and type;
  - each band as a small form: its limit with its unit and an Apply, then its verdict mark, clause and disposition;
  - the rule's tests beside it, rerun after each change;
  - the rule's changes against the signed version marked, the old limit struck through;
  - a refused limit says why on its field.
- **The draft workspace's band rules** link to their editor.

## Why

Step 13 of the build order (web-screens.md, `/studio/[packId]/rules/[ruleId]`: "change one rule, for example a band's limit, and see at once which tests pass or fail"; demo step 6's edit). The owner agreed on 2026-12-07 to build Pack Studio v1 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | changing a band's limit in the contract and the fake |
| `apps/web/src/routes/studio/[packId]/` (`+page.svelte`, `workspace.test.ts`, `rules/[ruleId]/` with its page and `rule.test.ts`), `e2e/studio.spec.ts` | the editor, the workspace's links, their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-14-studio` at `58af2a8`). Tests first, each failing before its change:

- `fake.test.ts`, R2's limit raised to 90 % with its tests passing and the change recorded, then lowered to 75 % failing T1 and T2; a limit out of order either way, not a number, on the last band, on a non-band rule, or in a pack with no draft refused: failed (no `setBandLimit`), then `src/lib/data/` 114 passed.
- `rule.test.ts`, each band with its verdict, clause and disposition, a limit applied with its tests and change, and a refusal on the field; `workspace.test.ts`, a band rule linking to its editor and a date rule not: failed (no editor, no link), then with the studio's other tests 123 passed; svelte-check 1562 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/studio.spec.ts`, in a draft of Core, R2's limit raised to 90 % with three of three tests passing and 85 % → 90 % shown, then lowered to 75 % with one of three passing and the failing tests named: failed on part 1's tip (`58af2a8`, no link to R2), then with the packs' tests 10 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Each limit is applied on its own with Apply, not on every keystroke, so a half-typed value never reruns the tests or shows an error.
- The source checks a limit against its neighbours and gives a field error, and the page shows the source's message, so the rule lives in one place.
- A band's limit is inclusive and must be strictly between its neighbours', so no value falls in two bands or in none.

## Known limits and follow-ups

- Adding or removing bands, and changing a band's verdict, clause or disposition.
- Rule types other than bands (enum, presence, expression, date, authority).
- Saving and signing the draft as a version: part 3.
