---
title: "apps/web: the Sovereignty page"
type: log
status: implemented
owner: R3
updated: 2026-12-01
date: 2026-12-01
branch: wp/WP-UI-04-sovereignty
pr: null
work_package: WP-UI-04
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the Sovereignty page

## What changed

- **Sovereignty in the contract** ([WP-UI-04, part 1](../../../architecture/frontend.md#wp-ui-04-part-1-the-sovereignty-page)): `Sovereignty` and `getSovereignty()`. It gives:
  - the external connections counted (absent when the egress monitor isn't running) and the last sample's time;
  - the canary's last result;
  - the surface audit and its time;
  - the default-deny state;
  - any connector or web broker switched on, with where it may reach.

  In the fake nothing leaves.
- **`/sovereignty`:**
  - the sovereignty view, large;
  - the surface audit with a verdict per surface, and a failing surface's reason;
  - the default-deny state;
  - connectors switched on, in amber.

  A monitor that isn't running says "Could not check", never zero. The shell gets a Sovereignty destination, and the egress indicator links to the page instead of a placeholder.
- **The icon registry follows the design system's table:** `sovereignty` is `globe-simple-x`, and `subject` is `cube-focus`. They were `shield-check` and `cube`, and `cube` is banned.

## Why

Step 8 of the build order (web-screens.md, `/sovereignty`: "show that nothing is leaving the building"); the pitch demo's first step. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | sovereignty in the contract and the fake |
| `apps/web/src/routes/sovereignty/` (`+page.ts`, `+page.svelte`, `sovereignty.test.ts`), `e2e/sovereignty.spec.ts` | the page and its tests |
| `apps/web/src/lib/ui/components/AppShell.svelte`, `EgressIndicator.svelte`, `src/lib/ui/icons/registry.json` | the destination, the indicator's link, the glyphs |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-01-case-tabs` at `931d4e8`). Tests first, each failing before its change:

- `fake.test.ts`, nothing leaving: failed (no `getSovereignty`), then `src/lib/data/` 91 passed.
- `sovereignty.test.ts`, the count, canary, sample, audit and firewall; "Could not check" without a count; a connector in amber: failed (no page), then 3 passed.
- `e2e/sovereignty.spec.ts`, the shell's Sovereignty to the page: failed without the destination, then with the cases' tests 8 passed on desktop and tablet.
- `npm run icons`: 181 Phosphor glyphs generated, the two changed ones among them.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The page shows the large view only. The compact view on receipts, and the count kept live, come with part 2, where the egress indicator starts asking too.
- The registry was changed to the design system's glyphs rather than the table to the registry's: the table records the decisions, and `cube` is on its banned list.

## Known limits and follow-ups

- The count doesn't update live yet, and Admin can't re-run the canary or the audit (part 2).
- No loading state yet (the blocks with skeleton values).
