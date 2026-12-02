---
title: "apps/web: the two-person and authority states"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-10-gate-states
pr: null
work_package: WP-UI-10
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the two-person and authority states

## What changed

- **The gate's other rules in the contract** ([WP-UI-10, part 3](../../../architecture/frontend.md#wp-ui-10-part-3-the-two-person-and-authority-states)): a `Gate` can list who has approved under the two-person rule, and carry an authority rule's result routing the approval to a higher role.
  - Under the two-person rule `decide`'s first approval releases nothing: the run stays at the gate and announces the approval with a new `sign-off` event, and the same person's second is refused.
  - Under an authority result, releasing is refused; withholding and returning still work.
  - An `Approval` says which state it's in, with the higher role.
- **The fake picks them by the question**, as it does its other demo runs: one asking for two people plays under the two-person rule; one about the batch size carries the stored run's authority result (R7, the Approver).
- **The sign-off panel:**
  - the first approver named, with anyone else able to give the second approval;
  - "You approved this once; it waits for a second person" for that person;
  - under authority, the higher role, then the rule, value, row and clause that routed it.

  Approve stays disabled for anyone who can't approve.
- **The approval queue** says what each approval waits for.

## Why

Step 11 of the build order (web-screens.md, the sign-off panel's M2 states: "approved once, waiting for a second person" and "this needs a higher `<Gate role>`"; demo step 4: "an `authority` rule routes the approval to a higher `<Gate role>`"), its last part. The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the two-person and authority rules in the contract and the fake |
| `apps/web/src/lib/ui/components/SignOffPanel.svelte`, `signoff.test.ts`, `src/routes/approvals/` (`+page.svelte`, `approvals.test.ts`), `e2e/approvals.spec.ts` | the panel's and the queue's states, and their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-10-maker-checker` at `35acea5`). Tests first, each failing before its change:

- `fake.test.ts`, a run held after one approval with the approver named, the same person's second refused and another person's releasing it; a question about the batch size routed to the Approver, its release refused and its withholding allowed: failed (no such rules), then `src/lib/data/` 102 passed.
- `signoff.test.ts`, the two-person state for the first approver and for anyone else, and the authority state with its rule and clause: failed (no such lines). `approvals.test.ts`, "Needs a higher role: Approver": failed (no role in the state). Then with the run view's and chat's tests 136 passed; svelte-check 1532 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/approvals.spec.ts`, a question about the batch size reaching the gate needing the Approver, in the panel and the queue: failed on maker-checker's tip (`35acea5`), then with the sign-off tests 10 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The first of two approvals is announced as a new `sign-off` event carrying the updated gate, so every open panel shows it without asking again, and the run's events are never changed after the fact.
- People are matched by id, not name, both for maker-checker and for the two-person rule.
- Under an authority result no one in the demo can approve: the session carries access roles only, and the higher role is the pack's. The panel says what it waits for, and withholding and returning still work.
- The fake picks the rules by keywords in the question, as it already does for its dropped-connection, server-down and sent-back runs; the policy engine will decide them for real.

## Known limits and follow-ups

- Nobody can hold a pack's higher role yet, so an authority-routed run can't be approved in the demo; that waits for the session to carry pack roles.
- The backend's `approval.decision` entries for each approval aren't shown yet.
- Delegation with expiry is WP-UI-18 (later).
