---
title: "apps/web: the QR codes on the receipt and the audit sheet"
type: log
status: implemented
owner: R3
updated: 2026-12-16
date: 2026-12-11
branch: wp/WP-UI-03-qr-code
pr: null
work_package: WP-UI-03
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the QR codes on the receipt and the audit sheet

## What changed

- **A record with a ledger entry carries a QR code for the verification page** at that entry ([WP-UI-03, part 4](../../../architecture/frontend.md#wp-ui-03-part-4-the-qr-codes)): on the receipt, under the ledger entry, with a link to the page; on the audit sheet, at the end of the footer.
- **`QrCode`**, a new component, draws the code from uqr's grid as one SVG path.
- **A new package:** uqr 0.1.3, licence MIT, pinned exactly, with no dependencies of its own.
- **The pitch demo's step 5** opens the verification page from the receipt's link.
- **The docs:** the frontend page's part 4, the screen spec's receipt, audit sheet, verification page and pitch demo, and the design system's audit sheet.

## Why

The screen spec puts a QR code on the receipt and in the audit sheet's footer, opening the verification page (web-screens.md; the design system's Print rules). It needed a new package, so it waited for the owner, who approved uqr 0.1.3 (MIT) on 2026-12-10 and asked for it to be named with its licence in the log and the pull request.

## Files

| Path | Change |
| --- | --- |
| `apps/web/package.json`, `package-lock.json` | uqr 0.1.3 (MIT), pinned |
| `apps/web/src/lib/ui/components/QrCode.svelte` | new: the code as one SVG path, dark on white, with a quiet zone of four modules |
| `apps/web/src/lib/ui/components/DetailsPanel.svelte` | the receipt's code and link under the ledger entry |
| `apps/web/src/routes/runs/[runId]/audit/+page.svelte` | the code at the end of the footer |
| `apps/web/src/lib/ui/components/qr-code.test.ts`, `signoff.test.ts`, `apps/web/src/routes/runs/[runId]/audit/audit.test.ts` | the tests |
| `apps/web/e2e/pitch-demo.spec.ts`, `verify.spec.ts`, `apps/web/src/routes/verify/[fingerprint]/+page.svelte` | step 5 from the receipt; comments that said the codes wait |
| `docs/architecture/frontend.md`, `web-screens.md`, `design-system.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch, stacked on `fix/WP-UI-06-sign-in-focus`, merged in at `07926d33`. Tests first:

- `npx vitest run src/lib/ui/components/qr-code.test.ts src/lib/ui/components/signoff.test.ts "src/routes/runs/[runId]/audit/audit.test.ts"`: before the component, all three files failed to load it. With `QrCode` alone, its own test passed and the other two failed: no link "Open the verification page" on the receipt, no image "QR code for this record's verification page" in the footer. With both wired: 24 passed.
- The licence, by hand: the installed `node_modules/uqr/package.json` declares `"license": "MIT"`, and its LICENSE file is the MIT licence (Copyright (c) Project Nayuki; Copyright (c) 2023 Anthony Fu). The lockfile gained only uqr. The build's `THIRD-PARTY-NOTICES.txt` lists uqr 0.1.3 with the MIT licence text, among 73 packages.
- ESLint and Prettier clean on the changed files; svelte-check 1579 files, 0 errors, 0 warnings; the design lint clean.
- The browser tests: the new step 5 alone, on `07926d33`, the branch without the codes, failed on desktop as it should, with no QR code in the receipt panel. On this branch, `npm run e2e -- e2e/pitch-demo.spec.ts e2e/run-view.spec.ts e2e/verify.spec.ts e2e/verify-signed-out.spec.ts`: 25 passed (12 desktop, 12 tablet, 1 on the server project).

`just check`, each recipe run directly on `029d8926`, the commit that adds this entry, as `just` isn't installed here, with the Mac kept awake (`caffeinate -dims`; the power log shows no sleep during the run): 18 of 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `07926d33`), the SBOM, the licence gate, the import scan and the bundle check; pytest 808 passed (97 deselected); the web lint and the design lint; svelte-check 1579 files, 0 errors, 0 warnings; Vitest 742 passed (119 files), and the tools' 21; the browser tests 101 passed (desktop, tablet and the server project).

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- uqr's own border makes the quiet zone, four modules as the QR standard asks, and the code is drawn from its grid rather than from its SVG string: nothing goes in as markup, and the colours come from the design system.
- Error correction M, which recovers 15% of the code and keeps it small enough for the footer.
- The primitive white and black (`--ref-white`, `--ref-black`), as the audit sheet's print rule already uses: a scanner needs dark on light, so the code doesn't follow the theme.
- The code carries the full address, from the page's own origin and base path; the link beside it is the in-app path.
- No ledger entry, no code: there is nothing yet to verify.

## Docs updated

`docs/architecture/frontend.md` (WP-UI-03, part 4, and the pitch demo's step 5), `web-screens.md` (the pitch demo, the receipt, the audit sheet and the verification page), `design-system.md` (Print: the audit sheet) and `docs/log/README.md`.

## Known limits and follow-ups

- The licence gate reads only the Python SBOM (its `--bundle` mode checks the bundled services' images), so npm packages are checked by hand, as above.
- The code carries the address the app was opened at, and a phone opens it only if it can reach that address: a deployment reached under another name will need its public address set somewhere (open).
- The browser test follows the link beside the code, not the code itself, as nothing in the project reads QR codes; the unit tests compare the drawn code with uqr's code for the expected address.
- A QR code inside the deliverable files themselves is not built.
