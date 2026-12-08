---
title: "apps/web: the evidence-pack export"
type: log
status: implemented
owner: R3
updated: 2026-12-07
date: 2026-12-07
branch: wp/WP-UI-12-evidence-pack
pr: null
work_package: WP-UI-12
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the evidence-pack export

## What changed

- **The evidence pack in the contract** ([WP-UI-12, part 3](../../../architecture/frontend.md#wp-ui-12-part-3-the-evidence-pack-export)): `EvidencePack`, from `getEvidencePack(runId)` for a decided run. It gives:
  - the zip's name;
  - what it holds: the deliverables, the run's ledger slice, the rule pack and its hash, the model ids, the verification report and the standalone verifier;
  - its classification and size;
  - the policy's decision: allowed, or denied naming the policy and why.

  `exportEvidencePack(runId)` writes an `export` ledger entry (group evidence) and gives the zip's `FileInfo` and the entry; a denied export is refused.
- **The fake** builds the manifest from the run's receipt and its entries in the chain, and denies a withheld run ("Released work only"). The zip is the backend's (§7.16): the fake hashes the manifest for the file card, and there is nothing to download.
- **The run view's receipt** gets Export evidence pack, with the `evidence-pack` glyph. It opens a dialog:
  - what the zip holds, its classification and size, and one Export;
  - once exported, the zip's file card and its ledger entry;
  - a denied export names the policy and why, with Export disabled.

## Why

Step 12 of the build order (web-screens.md, evidence-pack export: "download one released run as a zip an auditor can verify without 4CE running"), the last part of WP-UI-12; demo step 5 ends with an evidence pack verified on a second machine. The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | the evidence pack in the contract and the fake |
| `apps/web/src/lib/ui/components/EvidencePackDialog.svelte`, `evidence-pack.test.ts`, `ReceiptStrip.svelte`, `signoff.test.ts`, `src/routes/runs/[runId]/+page.svelte`, `e2e/ledger.spec.ts` | the dialog, the receipt's label, the run view, their tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-12-ledger-filters` at `ceed388`). Tests first, each failing before its change:

- `fake.test.ts`, the stored run's pack (its deliverable, entries 1041 to 1042, Core with its hash, allowed), the export writing entry 1043 with the zip's hash, and a withheld run denied by name: failed (no `getEvidencePack`), then `src/lib/data/` 107 passed.
- `evidence-pack.test.ts`, the dialog listing the contents and exporting to a file card with entry 1043, and a denial naming the policy with Export disabled; `signoff.test.ts`, the receipt's Export evidence pack: failed (no dialog, no label). Then with the run view's tests 126 and 7 passed; svelte-check 1540 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/ledger.spec.ts`, from the stored run's receipt to the zip's file card and entry 1043, then the ledger holding the `export` entry: failed on the ledger filters' tip (`ceed388`, no Export label), then with the sign-off tests 10 passed on desktop and tablet.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The manifest comes from the run's own receipt and chain entries, so the dialog can't list something the run didn't produce.
- The export entry carries the zip's hash in its outputs, as `file.write` carries a file's, and no file name, as the ledger requires.
- The dialog's actions are Export alone: its own close button is already named Close.
- The chat's receipt doesn't offer the export yet; the run view's is the demo's path.

## Known limits and follow-ups

- Building and downloading the zip, and the standalone verifier, are the backend's (§7.16, Phase 2, no WP id).
- A build that fails isn't shown yet; the fake's never does.
- The verification page (WP-UI-11) comes next, without its QR step, which waits for the owner.
