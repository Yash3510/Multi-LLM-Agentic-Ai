---
title: "apps/web: the ledger's filters"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-12-ledger-filters
pr: null
work_package: WP-UI-12
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the ledger's filters

## What changed

- **Entry groups in the contract** ([WP-UI-12, part 2](../../../architecture/frontend.md#wp-ui-12-part-2-the-ledgers-filters)): a `LedgerRecord` comes with its group, one of Appendix B's eight (`LedgerGroup`). The fake derives it from the entry type when listing, so it stays out of the hashed fields: identity entries, `config.change` and checkpoints are administration, file entries evidence, `approval.decision` sign-off, and pack entries packs.
- **`/ledger` filters** by group, run, case and pack, each a select whose choices are the values the entries carry. The filters live in the address (`?group=`, `?run=`, `?case=`, `?pack=`, beside `?at=`). With nothing matching, the page names the filters and links to every entry again.

## Why

Step 12 of the build order (web-screens.md, `/ledger`: "filter chips by entry group (Appendix B: run, decisions, calls, evidence, sign-off, packs, skills, administration), run, case and pack"). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | entry groups in the contract and the fake |
| `apps/web/src/routes/ledger/` (`+page.ts`, `+page.svelte`, `ledger.test.ts`), `e2e/ledger.spec.ts` | the filters and their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-12-ledger` at `95aeb29`). Tests first, each failing before its change:

- `fake.test.ts`, each entry's group, and the hash check now leaving the group out with the sealed mark: failed (no groups), then `src/lib/data/` 105 passed.
- `ledger.test.ts`, only the entries matching the address's filters, and the filters named when none match: failed (no filters), then 6 passed; svelte-check 1538 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/ledger.spec.ts`, choosing Sign-off in the Group select, leaving the stored run's decision with the filter in the address: failed on part 1's tip (`95aeb29`, no Group select), then with the packs' tests 10 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Selects rather than chips: eight groups and every run, case and pack don't fit as chips, and the kit's select is keyboard-friendly.
- The filters live in the address, as `?at=` does, so a filtered view can be shared and the back button undoes a filter. The page navigates through `appHref`, which the lint rule accepts as a resolved path.
- The group comes with each entry from the data source, since the server knows Appendix B's mapping; it isn't one of the hashed fields.

## Known limits and follow-ups

- New entries arriving live, paging back and virtualising come with the server's paged ledger.
- The groups with no documented entry types yet (run, decisions, calls, skills) show nothing when chosen.
- The evidence-pack export: part 3.
