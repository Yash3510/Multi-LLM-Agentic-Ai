---
title: "apps/web: the ledger"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-12-ledger
pr: null
work_package: WP-UI-12
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the ledger

## What changed

- **The ledger in the contract** ([WP-UI-12, part 1](../../../architecture/frontend.md#wp-ui-12-part-1-the-ledger)): `LedgerRecord`, an entry as the [ledger](../../../architecture/ledger.md#entries) records it, with whether a signed checkpoint covers it, and `LedgerView`: the latest entries in order, the chain's state and the latest checkpoint, from `listLedger()`.
- **The fake keeps its own chain**, hashed as the ledger hashes (SHA-256 of the fields as JSON with sorted keys):
  - a slice ending at the stored run's decision (1042), with a checkpoint signing 1038;
  - then each entry this source writes: activating a pack (`pack.activate`) or changing a person's access (`config.change`) now appends the next entry.

  Only entry types the ledger documents are used.
- **`/ledger`:**
  - the chain's state, then the entries as a compact table;
  - the previous hash links to the entry before, and a sealed entry is marked;
  - a row opens inline to its full hashes and refs, and `?at=` opens with that entry open;
  - a broken entry is a `stop` row.
- **The shell** gets a Ledger destination with the `ledger` glyph.
- **Maker-checker's check results** (WP-UI-10, parts 1 and 2) are recorded in its work-log entry.

## Why

Step 12 of the build order (web-screens.md, `/ledger`: "read the hash chain: every recorded action, in order, with its hashes, and whether the chain is intact"), its first part. The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the ledger in the contract, the fake's chain |
| `apps/web/src/routes/ledger/` (`+page.ts`, `+page.svelte`, `ledger.test.ts`), `src/lib/ui/components/AppShell.svelte`, `e2e/ledger.spec.ts` | the page, the shell's destination and their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-02-wp-wp-ui-10-maker-checker.md` | the docs, and maker-checker's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-10-gate-states` at `a4e78a9`). Tests first, each failing before its change:

- `fake.test.ts`, the chain ending at 1042, each entry linked to the one before, each hash recomputed as SHA-256 of its fields with sorted keys, intact and sealed up to 1038, and growing by a `pack.activate` entry: failed (no `listLedger`), then `src/lib/data/` 104 passed.
- `ledger.test.ts`, the status line, each column (the previous hash in the row, the entry's own only when opened), an opened entry's full hashes and refs, `?at=`, and a broken entry as an alert and a `stop` row: failed (no page), then 4 passed. With the shell's tests 7 passed; svelte-check 1537 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/ledger.spec.ts`, from the shell to the ledger, the chain intact through 1042, and the stored run's decision opening: failed on the stack without this work (`a4e78a9`, no Ledger destination), then with the packs' and sovereignty's tests 10 passed on desktop and tablet.
- The first try of that pair went wrong for a reason outside the test: the run on `a4e78a9` timed out starting its web server after 60 s, the server came up late, and the run here, started while it was still up, reused it and failed against the old build. Run again with the ports free, each in turn: the first failed for the right reason (no Ledger link) and the second passed.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The fake hashes its chain for real, rather than showing made-up hashes, so "intact" on the page is true of what it shows and a test can recompute every hash.
- The row shows the previous hash, not the entry's own, as the spec's columns have it; the entry's own hash is in the opened row, in full.
- A link to another entry (`?at=`) opens it beside any already open, rather than closing the others.
- The table isn't virtualised yet: the fake's chain is short, and paging back through older entries comes with the filters.

## Known limits and follow-ups

- The filters (entry group, run, case, pack), new entries arriving live, paging back and virtualising: part 2.
- The evidence-pack export: part 3.
- The actor is shown by name; the backend records `user:<id>`, so the server will resolve names.
