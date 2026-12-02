---
title: "apps/web: the pack switcher"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-01
branch: wp/WP-UI-13-pack-switcher
pr: null
work_package: WP-UI-13
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the pack switcher

## What changed

- **The working pack in the contract** ([WP-UI-13, part 2](../../../architecture/frontend.md#wp-ui-13-part-2-the-pack-switcher)): a `Pack`'s `vocabulary`, for now its word for the subject, and `getWorkingPack()` and `setWorkingPack(id)`, which refuses a pack that isn't active. The case list takes the working pack's word.
- **A working-pack store:**
  - switching asks the data source;
  - the pages' data reloads in the new words;
  - only then does the shell's word change, so no screen shows two vocabularies.

  A failed switch keeps the previous pack.
- **The switcher** at the top of the open sidebar: the working pack's title and risk tier, and a menu of the active packs once there are more. The shell's subject destination takes the working pack's word, and the page crossfades once on a switch. Activating a pack in the registry refreshes the switcher's list.
- **Step 8's check results** are recorded in its work-log entry.

## Why

Step 10 of the build order (web-screens.md, the pack switcher: "switch the working pack live, with no restart and no code change"). The build order puts it early "because swapping vocabulary across every screen built so far finds any label that was not taken from the pack". The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts`, `src/routes/packs/packs.test.ts` | the working pack and its words in the contract and the fake |
| `apps/web/src/lib/ui/working-pack.svelte.ts`, `working-pack.test.ts` | the store |
| `apps/web/src/lib/ui/components/PackSwitcher.svelte`, `pack-switcher.test.ts`, `AppShell.svelte`, `src/routes/packs/+page.svelte`, `e2e/packs.spec.ts` | the switcher, the shell, the registry's refresh, the browser test |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-01-wp-wp-ui-04-sovereignty-live.md` | the docs, and step 8's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-13-pack-registry` at `7cdbe4c`). Tests first, each failing before its change:

- `fake.test.ts`, the working pack switched, the case list's word following, an inactive pack refused: failed (no `getWorkingPack`), then with the registry's and the cases' tests 104 passed.
- `working-pack.test.ts`, loading, and the pages reloading while the old pack still shows, then a failed switch keeping it: failed (no store), then 2 passed.
- `pack-switcher.test.ts`, the title alone with one active pack and a menu with more: failed (no component), then 2 passed.
- `e2e/packs.spec.ts`, activating Batch checks and choosing it in the switcher: failed without the switcher in the shell, then with the cases', pitch demo's and sovereignty's tests 14 passed on desktop and tablet. Its first run found the switcher hidden: the sidebar starts collapsed, and the test now opens it, as a person would.

**Every check** on this branch's tip, `cbf5adc`, which holds part 1 too: each `just check` recipe run directly (`just` isn't installed here), all exit 0, in a separate checkout set up as a fresh clone is (`uv sync --all-packages --locked`, `npm ci`):

- `lint`: 248 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base origin/wp/WP-UI-13-pack-registry`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1516 files, 0 errors, 0 warnings. `web-test`: 105 files, 642 tests; tools 16 tests. `web-e2e`: 58 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The store reloads the pages before it changes the shell's word, so the swap is never half done; a counter of switches keys the page's one crossfade, so the first load doesn't crossfade.
- The switcher sits in the open sidebar with the shell's lists, not in each page's top bar.
- Only the subject's word is in a pack's vocabulary for now; document kinds and intents join as screens use them.

## Known limits and follow-ups

- The collapsed sidebar rail doesn't show the working pack; the switcher shows once the sidebar opens.
- The pack detail comes in part 3.
