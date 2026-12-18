---
title: "apps/web: the sign-in form's first field took focus late"
type: log
status: implemented
owner: R3
updated: 2026-12-11
date: 2026-12-11
branch: fix/WP-UI-06-sign-in-focus
pr: null
work_package: WP-UI-06
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the sign-in form's first field took focus late

## What changed

- **The sign-in form's first field takes focus only if focus hasn't moved since it appeared** ([the fix](../../../architecture/frontend.md#fix-the-sign-in-forms-first-field-took-focus-late)): still on the first frame, so the page has laid out, but not over a field the person has gone to in the meantime.
- **The docs:** the frontend page's fix and the design system's keyboard rules.

## Why

CI's macOS run on `d32219fb` (run 48563295330, attempt 2) failed one browser test, Pack Studio's on the tablet project: after Asha signed out, filling the sign-in form and pressing Sign in, the 4CE Administrator's user menu never appeared (`element(s) not found` within 5 s). Ubuntu and Windows passed everything. The owner asked for the cause, reproduced, and fixed in the test or the app, without longer timeouts, retries or skips, in this batch (2026-12-10).

The cause: the sign-in form focuses its email field on the first animation frame after the field appears (`AuthField`). Signing out is a route change, and the root layout crossfades routes with a view transition, which holds the page's frames back while it swaps the page. Playwright's `fill` focuses a field in one call and types in the next, so when that first frame came after the test had focused the password field and before it typed, the email field took the focus back: the password went into the email field, the password field stayed empty, and Sign in said "Enter your password." instead of signing in. A person on a slow machine, or a password manager, can meet the same race.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/ui/components/AuthField.svelte` | the first field takes focus only if focus hasn't moved since it appeared |
| `apps/web/src/lib/ui/components/sign-in.test.ts` | the first field's focus with its frame held back, and on switching to a new account |
| `docs/architecture/frontend.md`, `design-system.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch, stacked on `fix/WP-UI-10-stand-in-gaps` at `0594b7f8`. Tests first:

- `npx vitest run src/lib/ui/components/sign-in.test.ts` before the fix: 1 failed, the email field taking the focus from the password field when the held frame ran; 6 passed, among them the new test that switching to a new account focuses the name field, which guards what the fix keeps. After the fix: 7 passed.
- In the browser, with a throwaway spec, not committed, that signs Asha out and the 4CE Administrator in, run against the demo build:
  - Forced: the sign-in page's frames held until the password field took focus, then run after Playwright's focus and before its typing. Before the fix, 6 of 6 failed (desktop and tablet, 3 each) as CI did: no user menu, "Enter your password.", the password typed after the address in the email field, the password field empty, and one frame held, the email field's. After the fix, 6 of 6 passed; and the email field still took focus after signing out, 6 of 6. The demo build doesn't offer the switch to a new account, so only the unit test covers that.
  - Unforced: CI's Pack Studio flow and a shorter sign-out and sign-in, on the tablet project with 6 workers and the CPU slowed 4× (DevTools `Emulation.setCPUThrottlingRate`). Before the fix, 3 of 80 failed the same way, 2 of them in the Pack Studio flow; an earlier run of 16 with 4 workers at 6× had passed. After the fix, 160 of 160 passed (80 each).
- `npm run e2e -- e2e/studio.spec.ts e2e/pitch-demo.spec.ts e2e/sign-in.spec.ts`: 22 passed (desktop, tablet and the server project). The throwaway spec is kept outside the repository.
- ESLint and Prettier clean on the changed files.

`just check`, each recipe run directly on `72ac06f4`, the commit that adds this entry, as `just` isn't installed here: 18 of 18 passed, two of them on a second run. On the first run, 16 passed: ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `0594b7f8`), the SBOM, the licence gate, the import scan and the bundle check; pytest 808 passed (97 deselected); the web lint and the design lint; svelte-check 1576 files, 0 errors, 0 warnings; the tools' 21 tests. Vitest and the browser tests failed because the Mac was asleep, not because of the code. The lid was closed at 01:37 while the web lint ran, and `caffeinate -i` doesn't keep a Mac with its lid shut awake. The power log shows it then slept except for a few seconds every quarter of an hour, so the remaining recipes ran only in those seconds: one Vitest test ran past its 5 s limit, two Vitest workers didn't start, and the browser tests' server didn't answer within its 60 s. Run again on the same commit on 2026-12-15 under `caffeinate -dims`, with no sleep in the power log during the run: Vitest 739 passed (118 files); the browser tests 101 passed (desktop, tablet and the server project).

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The fix is in the app, not the test: a person on a slow machine, or a password manager, can move to the password field before that frame, and the password would land in the email field, in plain sight.
- The field still waits for the first frame before focusing, as the running app's sign-in does.
- Focus counts as moved only if it went somewhere else. If it is still where it was when the field appeared (the switch button, in Chrome) or on the page itself (where SvelteKit puts it after a route change), the field takes it.
- Pack Studio's browser test is unchanged: it waited correctly, and the race was the app's. `AuthField` is the only code in `apps/web/src` that focuses on a later frame.

## Docs updated

`docs/architecture/frontend.md` (the fix), `design-system.md` (Keyboard: a page's first field) and `docs/log/README.md`.

## Known limits and follow-ups

- The unforced failure needed load here, 3 times in 80; CI's macOS run on this batch's draft pull request is the check on the runner itself.
