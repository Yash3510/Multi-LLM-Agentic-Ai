---
title: "apps/web: a Skill Approver's way in"
type: log
status: implemented
owner: R3
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-SK-05-approver-way-in
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: a Skill Approver's way in

## What changed

- **The user menu offers Skills** ([WP-SK-05, part 4](../../../architecture/frontend.md#wp-sk-05-part-4-a-skill-approvers-way-in)) to a person who holds Skill Approver and isn't an Admin, where an Admin has Admin Panel.
- **The admin strip shows each link only to a person who may open its page:** a Skill Approver sees Skills alone.

## Why

The guard (part 2) let a Skill Approver open the Skills pages, but only by typing the address, and the strip offered them five links that would each have sent them home. web-screens.md asks that each admin item show only to the roles that may open it. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/ui/components/` (`UserMenu.svelte`, `AppShell.svelte`, `user-menu.test.ts`) | Skills in the user menu, and its test |
| `apps/web/src/routes/admin/` (`+layout.svelte`, `strip.test.ts`) | the strip's links by role, and their test |
| `apps/web/e2e/skills.spec.ts` | the browser test |
| `docs/architecture/frontend.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 3 at `2e85675e`. Tests first, with the tests at `274da4b0`:

- `npx vitest run src/lib/ui/components/user-menu.test.ts` with part 3's menu: 1 failed, 3 passed (no Skills row for a Skill Approver). `npx vitest run src/routes/admin/strip.test.ts` with part 3's strip: 1 failed (six links for somebody who may open one). With the code, those two files and the guard's own test: 3 files, 10 tests passed.
- `npx playwright test e2e/skills.spec.ts`: 4 passed (desktop and tablet).
- ESLint and Prettier clean on the changed files; the repo and neutrality checks exit 0 at each commit.

The full `just check` of this branch's tip is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **The menu asks for the roles each time it opens,** so a role given or taken shows at the next opening. If the roles can't be read, the row is left out and the menu, with Sign Out, still opens.
- **The strip goes by the account's role alone:** the guard lets nobody but an Admin or a Skill Approver this far.
- **The browser test goes Back to an admin page** rather than reloading it, since a reload starts the demo's data again.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-4-a-skill-approvers-way-in) (part 4), [web screens](../../../architecture/web-screens.md) (who may open the admin pages) and the [work log](../../README.md).

## Known limits and follow-ups

- When Back leads to a page the guard refuses, the person sees home, but the address bar keeps the refused page's address: SvelteKit 2.70.3 doesn't rewrite it when a redirect answers Back. Nothing of the page shows, and a reload puts the address right.
