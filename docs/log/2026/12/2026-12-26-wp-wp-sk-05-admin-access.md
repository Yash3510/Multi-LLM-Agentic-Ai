---
title: "apps/web: who may open the admin pages"
type: log
status: implemented
owner: R3
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-SK-05-admin-access
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: who may open the admin pages

## What changed

- **The admin layout's guard** ([WP-SK-05, part 2](../../../architecture/frontend.md#wp-sk-05-part-2-who-may-open-the-admin-pages)): an Admin opens every admin page; a Skill Approver opens `/admin/skills` and `/admin/skills/[skillId]` and no other; anyone else goes home, as before.
- **`mayOpenAdmin(route, role, roles)`** holds the rule, beside the layout in `routes/admin/access.ts`.
- **`myAccessRoles()`** gives the signed-in person's own access roles; the layout asks for them only for someone who isn't an Admin.
- **Not a security boundary:** the guard runs in the browser. The docs say so, and that the real backend must enforce the same rule.

## Why

The owner's decision of 2026-12-18, plan (c) for Skills: "Skill Approvers can open /admin/skills only; the rest of /admin stays admin-only", with tests both ways written first: a Skill Approver opens the Skills pages and is turned away from every other admin page; an Admin opens all of them; a person with neither role opens none. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/admin/` (`+layout.ts`, `access.ts`, `access.test.ts`) | the guard and its tests |
| `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`) | `myAccessRoles` and its test |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 1 at `3a7d2efe`. Tests first, with the tests at `0cf59731` and part 1's code:

- `npx vitest run src/routes/admin/access.test.ts src/lib/data/fake.test.ts`: `access.test.ts` couldn't load (there was no `./access`), and in `fake.test.ts` 1 failed (`source.myAccessRoles is not a function`) and 102 passed. With the code, the two files: 108 tests passed.
- The rule's tests hold it both ways. Put back to Admins alone for a moment: 1 failed, 4 passed. Widened to every admin page: 2 failed, 3 passed. Restored, all pass.
- With part 3's files also in the tree: svelte-check 1587 files, 0 errors, 0 warnings; the whole unit suite 121 files, 760 tests passed. ESLint and Prettier clean on the changed files.
- `uv run python tools/neutrality_check.py` and `repo_check.py`: exit 0 at each commit.

**Part 1's tip, `3a7d2efe`:** every recipe `just check` runs, run directly in a separate worktree: 17 of 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1577 files, 0 errors, 0 warnings; Vitest 118 files, 748 tests passed; the web tools' tests 3 files, 21 passed; Playwright 111 passed (1.9m). The docs check exits 1 for one reason, on every branch until the last of this stack refreshes it: `docs/state.md` was last updated 8 days ago, and it must be updated weekly. gitleaks wasn't run (not installed).

The full `just check` of this branch's tip is recorded in the entry for WP-SK-05, part 3.

## Decisions

- **The rule's tests walk every admin page the route files name,** so a new admin page is covered the day it's added, and the Skills pages are named even before they exist.
- **The rule lives beside the admin layout,** the one place that uses it.
- **An Admin's own visits skip the roles call:** the account's role already lets them in, as it did before.
- **The layout reads the route,** so moving between admin pages runs the guard again rather than trusting the first page's answer.
- **No browser test here:** there's no Skills page to open yet. Part 3 brings the page; part 4 brings a Skill Approver's way in to it, with the browser test of them opening it and being sent home from another admin page.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-2-who-may-open-the-admin-pages) (part 2), the [web data contract](../../../architecture/web-data-contract.md) (`myAccessRoles`), [web screens](../../../architecture/web-screens.md) (who may open the admin pages) and the [work log](../../README.md).

## Known limits and follow-ups

- The backend must enforce the same rule; until the skills service exists (WP-SK-01 to WP-SK-04), there is no server side to enforce it.
- On a dev build signed in to the 4CE server, the access roles still come from the fake, as the other admin data does.
