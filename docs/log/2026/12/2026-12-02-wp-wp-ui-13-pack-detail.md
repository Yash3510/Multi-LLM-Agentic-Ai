---
title: "apps/web: the pack detail"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-13-pack-detail
pr: null
work_package: WP-UI-13
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the pack detail

## What changed

- **A pack's detail in the contract** ([WP-UI-13, part 3](../../../architecture/frontend.md#wp-ui-13-part-3-the-pack-detail)): `PackDetail`, a `Pack` with its locales, minimum profile and hash, its rules, calculators and signed versions, and `getPack(id)`. The fake builds Core's from what it already holds, the stored run's rules and calculations and its pack hash; the other packs have no rules or calculators yet, and one version each.
- **`/packs/[packId]`:**
  - a header with the version, risk tier, locales and minimum profile;
  - tabs for Rules (a compact table with each rule's `pack@version` and the hash), Vocabulary, Calculators, Tests (a failing test named) and Versions (each with its hash, signers and ledger entry);
  - a tab with nothing in it says so.
- **The registry's pack titles** open their detail.
- **The pack switcher's check results** (parts 1 and 2) are recorded in its work-log entry.

## Why

Step 10 of the build order (web-screens.md, `/packs/[packId]`: "what one pack contains and proves"), its last part. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | a pack's detail in the contract and the fake |
| `apps/web/src/routes/packs/[packId]/` (`+page.ts`, `+page.svelte`, `pack.test.ts`), `src/routes/packs/+page.svelte`, `packs.test.ts`, `e2e/packs.spec.ts` | the page, the registry's links and their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-01-wp-wp-ui-13-pack-switcher.md` | the docs, and the switcher's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-13-pack-switcher` at `cbf5adc`). Tests first, each failing before its change:

- `fake.test.ts`, Core's detail with the stored run's rules, its calculators, tests and versions, an empty list for a pack with no calculators, and none for an unknown id: failed (no `getPack`), then `src/lib/data/` 94 passed.
- `pack.test.ts`, the header, a rule's row with `Core@1.0.0` and the short hash, each tab, and the empty Calculators tab saying so: failed (no page). `packs.test.ts`, a title linking to its detail: failed (no link). Then 7 passed; svelte-check 1521 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/packs.spec.ts`, from the registry to Core's detail and its Versions tab: failed on the commit before the page (`a24cabc`, no link to click), then with the cases', pitch demo's and sovereignty's tests 16 passed on desktop and tablet.

**Every check** on this branch's tip, `07574c7`, with the sovereignty store's pause merged in: each `just check` recipe run directly (`just` isn't installed here), all exit 0, in a separate checkout set up as a fresh clone is:

- `lint`: 249 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0 with `--base origin/wp/WP-UI-13-pack-switcher`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1521 files, 0 errors, 0 warnings. `web-test`: 106 files, 648 tests; tools 16 tests. `web-e2e`: 60 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The header is a definition list, as the case page's attributes are. The rules' table repeats `pack@version` and the short hash on each row, as the spec's rules table has them, so a row read alone still says which signed pack it came from.
- Hashes are 8 characters in the tables, as the design system has them where space is tight, with no hover tooltip.
- A rule's effective date shows as its ISO date; when it last decided a run shows as an age (`2h`), as the shell's lists show times.

## Known limits and follow-ups

- The full pack hash with Show all and Copy, as on the receipt, isn't on the page yet.
- No loading or error states yet, and tests don't run live.
- The vocabulary has only the subject's word.
- Merging steps 7, 8 and 10 into `4ce-core` waits for the owner.
