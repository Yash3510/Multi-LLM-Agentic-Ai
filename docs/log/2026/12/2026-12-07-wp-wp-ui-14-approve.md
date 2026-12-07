---
title: "apps/web: the approver's signature"
type: log
status: implemented
owner: R3
updated: 2026-12-07
date: 2026-12-07
branch: wp/WP-UI-14-approve
pr: null
work_package: WP-UI-14
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the approver's signature

## What changed

- **A Pack Approver's signature in the contract** ([WP-UI-14, part 4](../../../architecture/frontend.md#wp-ui-14-part-4-the-approvers-signature)): `StudioHome` says whether the person holds Pack Approver and lists the versions waiting for an approver (pack, version, author, ledger entry). `approveVersion(packId, version)` adds the approver's signature, making the version installable, and gives the ledger entry. Refused:
  - without Pack Approver;
  - from the version's own author;
  - for a version not waiting.
- **The fake** writes the approver's signature as `pack.sign` with the role `approver` (proposed, as in part 3), and remembers each version's author by id.
- **Pack Studio's home, for a Pack Approver:** "Waiting for an approver's signature", each version with Approve. It opens a dialog that names its author and signs only on the typed word `approve`, as the sign-off panel does. The entry written, or the refusal's reason, shows in the dialog, and an approved version leaves the list. Someone with neither role is told both roles.

## Why

Step 13 of the build order (web-screens.md, `/studio/[packId]/sign`: "Pack Approver adds the approver's signature that makes it installable (§7.1)"; `/studio`: "Pack Approver sees drafts waiting for a signature"), its last part. The owner agreed on 2026-12-07 to build Pack Studio v1 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the approver's signature in the contract and the fake |
| `apps/web/src/lib/ui/components/ApproveVersionDialog.svelte`, `approve-version.test.ts`, `src/routes/studio/` (`+page.svelte`, `studio.test.ts`), `e2e/studio.spec.ts` | the dialog, the home's waiting list, their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-14-sign` at `5b97774`). Tests first, each failing before its change:

- `fake.test.ts`, a version signed by its author waiting for an approver, its author refused, a second person refused without the role and accepted with it (entry 1046, their name added to its signers), and then not waiting: failed (no `approveVersion`), then `src/lib/data/` 117 passed.
- `approve-version.test.ts`, Approve released only on the typed word and showing the entry, and a refusal; `studio.test.ts`, a Pack Approver's waiting list opening the dialog, and both roles named for someone with neither: failed (no dialog, no list), then with the studio's other tests 133 passed; svelte-check 1569 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/studio.spec.ts`, with both roles given, signing 1.1.0, finding it waiting on the home, and its author's approval refused: failed on signing's tip (`5b97774`, no Approve button), then with the users' tests 12 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The approver approves from Pack Studio's home, where the spec has a Pack Approver find the versions waiting; the sign page stays the author's.
- The typed word `approve` releases, as in the sign-off panel, so a reflex can't sign.
- A version's author is matched by id, not name, so a person who shares a name isn't mistaken for them.
- The browser test can't sign in a second person within the demo's page, so it checks the refusal; a second person's approval is in the unit tests.

## Known limits and follow-ups

- Installing or upgrading to an approved version (`/packs/install`, later).
- A second person approving within the demo (the pitch demo, step 15, settles how people switch).
- `pack.sign` is still a proposed entry type (WP-PK-03).
