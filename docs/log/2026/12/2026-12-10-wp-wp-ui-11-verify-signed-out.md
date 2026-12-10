---
title: "apps/web: the verification page signed out"
type: log
status: implemented
owner: R3
updated: 2026-12-10
date: 2026-12-10
branch: wp/WP-UI-11-verify-signed-out
pr: null
work_package: WP-UI-11
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the verification page signed out

## What changed

- **Anyone may open the verification page** ([part 2](../../../architecture/frontend.md#wp-ui-11-part-2-the-verification-page-signed-out)). The sign-in guard lets `/verify/[fingerprint]` through for someone signed out, and the root layout then draws it outside the app shell. Signed out, it shows the result, the fingerprint, the ledger entry (named, not linked: the ledger needs signing in), the chain, whether a signed checkpoint covers it, and when it was released, with "Sign in to see the run, its subject and who approved it". Its own top bar has the logomark and the page's name, without the egress pill. Signed in, nothing changes.
- **The release time is for anyone:** `Verification.releasedAt`, moved out of `release`, which keeps the run, its subject and its approver for a signed-in person. The page's loader leaves `release` out for someone signed out, as a dev build's fake doesn't share the server's session.
- **The docs:** web screens' verification page and its open question 4, the data contract's `verifyRelease` and `currentUser`, and the frontend page's part 2.

## Why

The owner put opening `/verify` signed out on hold on 2026-12-08 and took it off hold on 2026-12-10 ("Build signed-out /verify and the demo snapshots, the two screens that were on hold"). A QR code on a deliverable is scanned by whoever holds it; the spec's open question 4 proposes what someone signed out sees, and this builds that. The owner asked for no pull requests (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/+layout.ts`, `+layout.svelte` | the guard lets the verification page through, drawn outside the app shell when signed out |
| `apps/web/src/routes/verify/[fingerprint]/+page.ts`, `+page.svelte`, `verify.test.ts` | the signed-out view, and the release time for anyone |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | `Verification.releasedAt` |
| `apps/web/e2e/verify-signed-out.spec.ts`, `apps/web/playwright.config.ts` | the browser test, on the dev build with a throwaway 4CE server |
| `docs/architecture/frontend.md`, `web-screens.md`, `web-data-contract.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch from `4ce-core` at `d32219fb`. Tests first, each failing before the change (`cde51228`):

- `fake.test.ts`, the release time still given to someone signed out: failed against `d32219fb` (`expected undefined to deeply equal Any<String>`).
- `verify.test.ts`, run against `d32219fb`'s page: the signed-out view (the entry named but not linked, the release time, the sign-in link, no approver, no egress pill) failed, as the entry was a link; the signed-in view failed on the release time, which its data now gives as `releasedAt`. Then `npx vitest run src/routes/verify src/lib/data/fake.test.ts`: 99 passed.
- `e2e/verify-signed-out.spec.ts` (`npm run e2e -- e2e/verify-signed-out.spec.ts --project=server`): failed against `d32219fb`, as the page sent someone signed out to sign in. Then, with the sign-in and verification browser tests, `--project=server --project=desktop --project=tablet`: 7 passed.
- ESLint, Prettier and the design lint clean on the changed files; svelte-check 1576 files, 0 errors, 0 warnings.
- In a browser, on the dev build's test server signed out, at 1440 × 900 in light and dark and at 390 × 844: the result, the fingerprint in groups of four, the entry, the chain, the checkpoint line, the release time and the sign-in line, under the logomark's top bar, with no app shell.

`just check`, each recipe run directly on `28a263d8`, the commit that adds this entry, as `just` isn't installed here, with the Mac kept awake (`caffeinate -i`; the power log shows no sleep during the run): all 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `d32219fb`), the SBOM, the licence gate, the import scan and the bundle check; pytest 808 passed (97 deselected); the web lint and the design lint; svelte-check 1576 files, 0 errors, 0 warnings; Vitest 733 passed, and the tools' 21; Playwright 101 passed (desktop, tablet and the server project).

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Signed out shows what the spec's open question 4 proposes: the result, the ledger position, the release time and the chain status, with the fingerprint; the run, its subject and its approver after signing in.
- The release time moved out of `release` into `releasedAt`, so the type says which parts anyone may see.
- Signed out, the ledger entry isn't linked, as the ledger page needs signing in; nor is the egress pill shown, as it opens the Sovereignty page.
- The page's loader leaves the release out for someone signed out, though the fake does too, because a dev build's fake never sees the server's session.
- The browser test runs in the `server` project: the demo build always starts signed in, and a reload signs it in again.

## Docs updated

`docs/architecture/frontend.md` (part 2, and part 1's out of scope), `web-screens.md` (the verification page and open question 4), `web-data-contract.md` (`verifyRelease`, `currentUser`) and `docs/log/README.md`.

## Known limits and follow-ups

- Signing in from the page lands on a new chat, as sign-in always does; the page isn't opened again.
- The QR codes that will open it still wait for the owner's yes to a package.
- Any signed-in person sees the details; the server will decide by access to the run.
