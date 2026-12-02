---
title: "apps/web: maker-checker in the sign-off panel"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-10-maker-checker
pr: null
work_package: WP-UI-10
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: maker-checker in the sign-off panel

## What changed

- **Maker-checker in the contract** ([WP-UI-10, part 2](../../../architecture/frontend.md#wp-ui-10-part-2-maker-checker-in-the-sign-off-panel)): a run's `SignOffRequest` carries its `Gate`: the gate role that must decide, who started the run, and whether maker-checker applies. When it does, `decide` refuses the starter's approval, saying why, and the queue doesn't route the run to them. Withholding and returning stay theirs.
- **The fake stands in for the policy engine:** maker-checker applies to a run asked while the working pack is tier 2 or above. Under Core (tier 1) nothing changes.
- **The sign-off panel**, told who is signed in:
  - names who approves, in the working pack's words;
  - tells a run's starter under maker-checker that someone else must approve, with Approve disabled.
- **The role-name lookup** moves beside the role list, now that the access list, the queue and the panel use it.
- **The users screen's check results** (WP-UI-15, parts 1 and 2) are recorded in its work-log entry.

## Why

Step 11 of the build order (web-screens.md, the sign-off panel's M2 states: "you started this run, so someone else must approve"; demo step 3: "a second person approves"). The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the gate and maker-checker in the contract and the fake |
| `apps/web/src/lib/ui/components/SignOffPanel.svelte`, `signoff.test.ts`, `AccessList.svelte`, `src/routes/approvals/+page.svelte`, `src/routes/c/[id]/+page.svelte`, `src/routes/runs/[runId]/+page.svelte`, `e2e/approvals.spec.ts` | the panel's state, the shared role name, the pages that dock the panel, the browser test |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-02-wp-wp-ui-15-role-names.md` | the docs, and the users screen's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-10-approvals` at `79b6a3c`). Tests first, each failing before its change:

- `fake.test.ts`, a run asked under Batch checks carrying the gate with maker-checker, its starter's approval refused while their withholding goes through, and the run not theirs to decide; under Core, no maker-checker: failed (no gate), then `src/lib/data/` 100 passed.
- `signoff.test.ts`, the starter told someone else must approve with Approve disabled and Withhold still working, and anyone else seeing who approves and able to approve: failed (no gate line). Then with the access list's, queue's, run view's and chat's tests 136 passed; svelte-check 1532 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/approvals.spec.ts`, with Batch checks the working pack, the docked panel telling the run's starter that someone else must approve: failed on the queue's tip (`79b6a3c`), then with the sign-off and packs tests 14 passed on desktop and tablet.

**Every check** on this branch's tip, `35acea5`, which holds part 1 too: each `just check` recipe run directly (`just` isn't installed here), all exit 0, in a separate checkout set up as a fresh clone is:

- `lint`: 253 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0 with `--base origin/wp/WP-UI-10-approvals`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1532 files, 0 errors, 0 warnings. `web-test`: 109 files, 665 tests; tools 16 tests. `web-e2e`: 68 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The gate travels on the sign-off request, so the panel shows exactly what the source will enforce; the source refuses the starter's approval whatever the page shows.
- Under maker-checker the starter can still withhold or return their own run: the rule keeps a person from releasing their own work, not from stopping it.
- The fake turns maker-checker on from tier 2, not only at tier 3 as §4.5 requires, so the demo's second sector pack needs a second person; the policy engine will decide this for real.

## Known limits and follow-ups

- The two-person and authority states come in part 3.
- In the demo build a second person can't yet sign in and approve without reloading, which would lose the run (the pitch demo, step 15, settles how).
