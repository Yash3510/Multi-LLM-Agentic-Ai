---
title: "apps/web: the pack registry"
type: log
status: implemented
owner: R3
updated: 2026-12-01
date: 2026-12-01
branch: wp/WP-UI-13-pack-registry
pr: null
work_package: WP-UI-13
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the pack registry

## What changed

- **Packs in the contract** ([WP-UI-13, part 1](../../../architecture/frontend.md#wp-ui-13-part-1-the-pack-registry)): `Pack`, `listPacks()` and `setPackActive(id, active)`, which gives back the pack and the ledger entry written. Activating a pack without its approver's signature, with a failing test or with a needed pack inactive is refused, saying why (§7.1). The fake has four packs, one of each kind of case.
- **`/packs`:**
  - the packs as a table at default density: the `pack` glyph and title, kind, version, risk tier, signatures, tests, whether active, and what each needs;
  - an Admin's Activate and Deactivate, after a question naming the ledger entry;
  - the entry written, or the refusal's reason, shown on the page.
- **The shell** gets a Packs destination.

## Why

Step 10 of the build order (web-screens.md, `/packs`: "the installed packs, whether each can be trusted, and which ones are active"), the first M2 step; knowledge (step 9) waits, as the owner decided on 2026-11-25. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | packs in the contract and the fake |
| `apps/web/src/routes/packs/` (`+page.ts`, `+page.svelte`, `packs.test.ts`), `e2e/packs.spec.ts` | the registry and its tests |
| `apps/web/src/lib/ui/components/AppShell.svelte` | the Packs destination |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-04-sovereignty-live` at `8e2c505`). Tests first, each failing before its change:

- `fake.test.ts`, the packs, an activation with its ledger entry, and the refusals: failed (no `listPacks`), then `src/lib/data/` 92 passed.
- `packs.test.ts`, each column, the question naming `pack.activate`, a refusal, an activation, and no switch for a non-Admin: failed (no page), then 4 passed.
- `e2e/packs.spec.ts`, from the shell to the registry and activating the ready pack: failed without the destination, then with the pitch demo's and sovereignty's tests 6 passed on desktop and tablet.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The page shows the outcome itself, as an alert for a refusal and a status for the entry written, rather than a toast, so it stays beside the pack and its reason can be read.
- The switch is offered to an Admin by the session's role, as the workspace pages do; the server decides in the end. The spec's Pack Approver role isn't in the session yet.
- Deactivating a pack others need isn't refused in the fake; the backend's rule will say.

## Known limits and follow-ups

- No empty, loading or live states (tests running on activation) yet.
- The Pack Approver role, once the session carries roles beyond Admin.
- The registry's `pack` glyph is the registry's `package`, which the design system bans in favour of an owned cube; the owned glyph isn't drawn yet.
