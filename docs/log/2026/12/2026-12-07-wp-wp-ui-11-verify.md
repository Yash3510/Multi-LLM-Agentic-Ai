---
title: "apps/web: the verification page"
type: log
status: implemented
owner: R3
updated: 2026-12-07
date: 2026-12-07
branch: wp/WP-UI-11-verify
pr: null
work_package: WP-UI-11
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the verification page

## What changed

- **A release looked up by its fingerprint** ([WP-UI-11, part 1](../../../architecture/frontend.md#wp-ui-11-part-1-the-verification-page)): `Verification`, from `verifyRelease(fingerprint, at?)`. It gives:
  - the result: released and unchanged, no record, or could not check;
  - the release's ledger entry, the chain checked from it, and the latest signed checkpoint;
  - for a signed-in person, the run, subject, approver and time.

  `at` is the ledger position a code carries; a release found elsewhere is no record at that position.
- **The fake** finds a released run by the fingerprint on its receipt and its decision's entry in the chain (the stored run, at 1042). The ledger's hashing is now one function, shared with the ledger page.
- **`/verify/[fingerprint]?at=`:**
  - one large result, never "valid" when the lookup fails;
  - the fingerprint in full, in groups of four, with Copy;
  - the ledger entry (linking to it on the ledger), the chain, and whether a signed checkpoint covers it yet;
  - the release's details;
  - a broken chain as a `stop` row ("entry N was changed after it was written");
  - a malformed fingerprint isn't looked up.

  One column, for a scanning device.

## Why

Step 12 of the build order (web-screens.md, `/verify/[fingerprint]`: "someone scans the QR code on a deliverable and sees whether that exact released text is in the ledger, unchanged, and when and by whom it was released"; demo step 5), its last part. The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source; the QR codes on deliverables wait for the owner's go. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the lookup in the contract and the fake |
| `apps/web/src/routes/verify/[fingerprint]/` (`+page.ts`, `+page.svelte`, `verify.test.ts`), `e2e/verify.spec.ts` | the page and its tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-12-evidence-pack` at `9dd132e`). Tests first, each failing before its change:

- `fake.test.ts`, the stored run's release at 1042 with its details, no record for another fingerprint or position, and no details when signed out: failed (no `verifyRelease`), then `src/lib/data/` 110 passed.
- `verify.test.ts`, each result (released with its fingerprint, entry, chain, checkpoint and details; no record; could not check, saying nothing of "unchanged"; a broken chain; a malformed fingerprint): failed (no page), then 5 passed; svelte-check 1545 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/verify.spec.ts`, the stored run's fingerprint at 1042 released and linking to its run, and no record at 1041: failed on the evidence pack's tip (`9dd132e`, no page), then with the ledger's tests 10 passed on desktop and tablet.
- Looked at on the dev server at tablet width (released) and phone width in dark (no record).

**Every check** on `0d045ce`, which holds step 12's other parts (the ledger, its filters and the evidence-pack export): each `just check` recipe run directly (`just` isn't installed here), all exit 0, in a separate checkout set up as a fresh clone is:

- `lint`: 258 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0 with `--base origin/wp/WP-UI-12-evidence-pack`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1546 files, 0 errors, 0 warnings. `web-test`: 112 files, 691 tests; tools 16 tests. `web-e2e`: 80 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- A broken chain is its own result, "Changed after it was written", not "Released": a release can't be called unchanged when the chain after it doesn't check.
- The page stays behind the session, as every page is: opening it signed out, as the spec's "anyone who scans" suggests, would change the sign-in guard, which the owner's go-ahead excluded. The release's details are already left out for someone signed out, so the page is ready for it.
- The ledger entry links to the ledger with `?at=`, so the release opens there.

## Known limits and follow-ups

- The QR codes on deliverables (§7.16) wait for the owner's go; the page opens from its address.
- Opening the page signed out needs the owner's decision (the spec's open question), as it changes the sign-in guard.
- A checkpoint's signature isn't checked in the browser; the server's verification gives it.
- No loading state yet ("Checking the ledger").
