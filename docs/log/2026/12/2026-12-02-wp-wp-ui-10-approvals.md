---
title: "apps/web: the approval queue"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-10-approvals
pr: null
work_package: WP-UI-10
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the approval queue

## What changed

- **The approval queue in the contract** ([WP-UI-10, part 1](../../../architecture/frontend.md#wp-ui-10-part-1-the-approval-queue)): `Approval` and `ApprovalQueue`, and `listApprovals()`. Each approval says what waits (the run's question, and its subject when there is one), the pack, the classification, the gate role that must decide, who asked and since when, its state, and whether it's the signed-in person's to decide or theirs as the asker. The queue also gives the person's access roles that were checked. In the fake, a run waiting at the gate is pending for a Reviewer, asked for by whoever started it, until it is decided.
- **`/approvals`:**
  - the approvals at comfortable density, oldest first;
  - the gate role in the working pack's name;
  - All, For me to decide and I asked for;
  - each run's question opens its sign-off page;
  - with nothing waiting, the page names the roles it checked.
- **The shell** gets an Approvals destination with the `sign-off` glyph.

## Why

Step 11 of the build order (web-screens.md, `/approvals`: "every pending approval a person may decide, durable across reloads and restarts, oldest first"), the first part of WP-UI-10: the demo's second person has to find the work waiting for them. The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the approval queue in the contract and the fake |
| `apps/web/src/routes/approvals/` (`+page.ts`, `+page.svelte`, `approvals.test.ts`), `src/lib/ui/components/AppShell.svelte`, `e2e/approvals.spec.ts` | the queue, the shell's destination and their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-15-role-names` at `dd46ad7`). Tests first, each failing before its change:

- `fake.test.ts`, a run at the gate listed as pending and asked for by its starter, for the person to decide once they hold the Reviewer role, and gone once decided: failed (no `listApprovals`), then `src/lib/data/` 98 passed.
- `approvals.test.ts`, each column with links that encode their ids, the gate role in the working pack's name, the two filters, and the empty state naming the roles checked: failed (no page), then 4 passed. With the shell's tests 7 passed; svelte-check 1531 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/approvals.spec.ts`, a run that reaches the gate found through the shell's Approvals, then opening its sign-off page: failed on the stack without this work (`dd46ad7`, no Approvals destination), then with the sign-off and users tests 10 passed on desktop and tablet.
- Looked at on the dev server: empty, and with a run waiting.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Whether an approval is the person's to decide comes from the data source, as the spec's "with the reason each one is routed to them" asks: the backend routes, and the page only shows it.
- The filters are a segmented control, as the case list's are, rather than chips.
- The queue counts a run as waiting from the moment it reached the gate.
- The fake's admin holds only the Admin role, so the demo person's For me to decide is empty until they're given the Reviewer role; the queue says which roles it checked.

## Known limits and follow-ups

- The sign-off panel's maker-checker, two-person and authority states come in part 2.
- No pending count on the destination, and new requests don't arrive live yet.
- Routing by role and authority needs the policy engine (§7.4), which has no WP id yet.
