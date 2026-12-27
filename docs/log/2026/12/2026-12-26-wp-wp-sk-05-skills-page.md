---
title: "apps/web: the Skills page"
type: log
status: implemented
owner: R3
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-SK-05-skills-page
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the Skills page

## What changed

- **`/admin/skills`** ([WP-SK-05, part 3](../../../architecture/frontend.md#wp-sk-05-part-3-the-skills-page)), read-only for now: the installed skills as a table at default density, with the skill and its `skill` glyph, its source, version, status, whom it's approved for and what it may do in plain words. A draft says how many approvals it still needs.
- **Its states:** skeleton rows while the list loads, a refusal with its reason, and, with only the built-in skills installed, the empty state under them.
- **The admin strip gains Skills,** after Users, as web-screens.md orders it.

## Why

Step 14 of the build order, skills: the Skills page the owner approved on 2026-12-18 ("Yes to all"), built in small stacked branches as the owner asked. Each skill's page, the actions and installing follow in their own parts. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/admin/skills/` (`+page.ts`, `+page.svelte`, `words.ts`, `skills.test.ts`, `words.test.ts`) | the page, its words and their tests |
| `apps/web/src/routes/admin/+layout.svelte` | Skills in the admin strip |
| `apps/web/e2e/skills.spec.ts` | the browser test |
| `docs/architecture/frontend.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 2 at `77ea2e3b`. Tests first, with the tests at `d01a762b` and part 2's code:

- `npx vitest run src/routes/admin/skills`: both files failed to load (there was no `./+page.svelte` and no `./words`). With the code: 2 files, 6 tests passed; the whole suite, 121 files, 760 tests passed.
- `npx playwright test e2e/skills.spec.ts`: 2 passed (desktop and tablet).
- `npm run check`: svelte-check 1587 files, 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files; the repo and neutrality checks exit 0 at each commit.

**Part 2's tip, `77ea2e3b`:** every recipe `just check` runs, run directly in a separate worktree: 17 of 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1579 files, 0 errors, 0 warnings; Vitest 119 files, 754 tests passed; the web tools' tests 3 files, 21 passed; Playwright 111 passed. The browser tests first exited 1 because their ports were taken by another worktree's run; that step was run again alone, with the result given here. The docs check exits 1 for `docs/state.md`'s age alone, as for part 1. gitleaks wasn't run (not installed).

The full `just check` of this branch's tip, and of every later one, is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **Read-only first:** the table and its states land before the actions, to keep each branch small.
- **The words live beside the page** (`words.ts`), where the skill's page will also use them, rather than in the shared UI library.
- **"Approved for" shows a dash until someone approves;** a disabled skill keeps whom it was approved for.
- **The empty state sits under the built-in skills** rather than replacing the table, since they are always installed.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-3-the-skills-page) (part 3), [web screens](../../../architecture/web-screens.md) (`/admin/skills`, built so far) and the [work log](../../README.md).

## Known limits and follow-ups

- No actions yet: approving, disabling and uninstalling come in part 6 and installing after it, so the empty state has no action yet.
- Names aren't links until the skill's page exists (part 5).
- A Skill Approver who isn't an Admin has no way in from the app until part 4.
