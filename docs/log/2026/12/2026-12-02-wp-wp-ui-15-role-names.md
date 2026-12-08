---
title: "apps/web: the packs' names for the roles"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-15-role-names
pr: null
work_package: WP-UI-15
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the packs' names for the roles

## What changed

- **A pack's names for the roles** ([WP-UI-15, part 2](../../../architecture/frontend.md#wp-ui-15-part-2-the-packs-names-for-the-roles)): a `Pack`'s `vocabulary` gains `roles`, its names for any core access roles it renames, such as its `<Gate role>` for Reviewer. In the fake, Core keeps the core names; Batch checks names its Reviewer "Release reviewer", Document checks "Document checker" and Dimension checks "Part checker".
- **The Access roles tab** shows the working pack's names; its dialog gives the core role under a renamed one.
- **A Role names tab** on People (`/admin/users/roles`), read-only: a row per core role and a column per active pack, each cell that pack's name for the role, a kept core name quieter.
- **The pack detail's check results** are recorded in its work-log entry.

## Why

Step 11 of the build order (web-screens.md, `/admin/users`: "a read-only tab showing how each active pack's role names map onto the core roles"; People: "Packs rename them; the UI always shows the pack's label"). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the packs' names for the roles in the contract and the fake |
| `apps/web/src/lib/ui/components/AccessList.svelte`, `access-list.test.ts`, `RoleMap.svelte`, `role-map.test.ts`, `src/routes/admin/users/[tab]/` (`+page.ts`, `+page.svelte`), `e2e/users.spec.ts` | the names on the Access roles tab, the Role names tab, their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-02-wp-wp-ui-13-pack-detail.md` | the docs, and the pack detail's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-15-users` at `69fb008`). Tests first, each failing before its change:

- `fake.test.ts`, the packs' names for the roles, with Core keeping the core names: failed (no names), then `src/lib/data/` 97 passed.
- `access-list.test.ts`, the working pack's name for a role in the row, and the core role as a renamed checkbox's description: failed (core names only). `role-map.test.ts`, a column per active pack with a pack's own name for the Reviewer and the core name for the Author: failed (no component). Then with the registry's, switcher's and People's tests 113 passed; svelte-check 1526 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/users.spec.ts`, activating Batch checks, then People's Role names showing its name for the Reviewer: failed on part 1's tip (`69fb008`, no Role names tab), then with the packs' and sovereignty's tests 12 passed on desktop and tablet.

**Every check** on this branch's tip, `dd46ad7`, which holds part 1 too: each `just check` recipe run directly (`just` isn't installed here), all exit 0, in a separate checkout set up as a fresh clone is:

- `lint`: 251 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0 with `--base origin/wp/WP-UI-15-users`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1526 files, 0 errors, 0 warnings. `web-test`: 108 files, 656 tests; tools 16 tests. `web-e2e`: 64 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- A pack names only the roles it renames; any other keeps the core name, so a pack with no names needs nothing written.
- The role list lives in the access list's module script and the role map imports it, as the verdict marks share theirs: two screens need it, and they must agree on the order.
- The browser test reaches People through the shell's user menu, not by loading the address: the demo's data lives in the page, so a reload would undo the activation.

## Known limits and follow-ups

- Other screens don't take the pack's names for roles yet, such as the sign-off panel's `<Gate role>`; that comes with WP-UI-10.
- A pack's names are edited in Pack Studio (step 13).
