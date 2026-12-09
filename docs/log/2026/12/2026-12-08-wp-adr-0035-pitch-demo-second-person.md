---
title: "apps/web: the demo's second person signs in"
type: log
status: implemented
owner: R3
updated: 2026-12-09
date: 2026-12-08
branch: wp/ADR-0035-pitch-demo-second-person
pr: null
work_package: "ADR-0035 §13 (no WP id in §12)"
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the demo's second person signs in

## What changed

- **The fake signs in as the demo's own people** ([the pitch demo, part 2](../../../architecture/frontend.md#the-pitch-demo-part-2-the-second-person-signs-in)). An email that belongs to one of them (Asha Rao, the 4CE Administrator, or anyone added on People) signs in as that person, with their id, name and role, so the access roles kept by id come too. A locked person is refused ("This account is locked, so it can't sign in until it's unlocked."), as the users screen's Lock dialog promises. Whoever signs out keeps their account. Only an email the demo doesn't know makes a new person, named from the part before the @, as before. Sign-up refuses an email that already has an account, as adding a person does.
- **The pitch demo's step 3 goes on** past the starter's refusal. The 4CE Administrator is made a Reviewer on the access roles screen; the run's starter, Asha, signs out; the 4CE Administrator signs in on the sign-in page, finds the work under "For me to decide" and approves it: "Released by 4CE Administrator".
- No screen changes, and no demo-only controls.

## Why

The owner chose option A on 2026-12-08 ("Yes, option A"), asked through the reviewing session, which described both [options](2026-12-08-wp-wp-ui-16-notices.md#a-second-person-in-the-demo-two-options) and recommended A: the presenter uses Sign Out and the sign-in page, as a real deployment works, with nothing new on screen.

Before, the fake made a new person at every sign-in. Whoever signed out was lost, and a run's starter who signed in again came back as someone new, with a new id, who could approve their own run past maker-checker.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/fake.ts` | sign-in as the demo's own people; signing out keeps the account; sign-up refuses a taken email |
| `apps/web/src/lib/data/source.test.ts`, `fake.test.ts` | the session's and maker-checker's new tests |
| `apps/web/e2e/pitch-demo.spec.ts` | step 3 through to the second person's approval |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch, from the notices page's tip `bcb037e`:

- Vitest, before the change: the four new tests failed. Signing in as `admin@4ce.local` made a new person rather than the 4CE Administrator; signing in again with the same unknown email made a different person; sign-up with Asha's email made a new person; and Asha, signing in again, approved her own run (the refusal's promise resolved). A fifth, added once the lock was seen to matter, failed the same way: a locked 4CE Administrator signed in. After the change, `npx vitest run src/lib/data/`: 124 passed. ESLint and Prettier clean on the changed files.
- In the browser, on the demo build's dev server at 1280 × 800: the whole of step 3, from activating Batch checks to "Released by 4CE Administrator", with the gate saying "Who approves: Release reviewer, not Asha Rao, who started it". And with the 4CE Administrator locked, the sign-in page shows the refusal.

- Playwright, the pitch demo's step 3 before the change (the new test against the fake as it was at `bcb037e`): failed at the second sign-in. Signing in as `admin@4ce.local` made a new person named "admin", so the user menu never named the 4CE Administrator. After the change it passed.
- `just check`, each recipe run directly on `8ded7107`, as `just` isn't installed here, with the Mac kept awake (`caffeinate -i`): all 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `bcb037e`), the SBOM, the licence gate, the import scan and the bundle check; pytest 807 passed (97 deselected); the web lint and the design lint; svelte-check 1575 files, 0 errors, 0 warnings; Vitest 729 passed, and the tools' 21; Playwright 100 passed on desktop and tablet.
- A first run on the same commit failed two recipes: three Vitest tests timed out at 5 s (the Sovereignty page's live count, the admin settings tabs and the settings dialog's search), and Playwright's web server didn't start within 60 s. The Mac was asleep with its lid closed; its power log shows it asleep through that run, waking for a few seconds every 11 to 17 minutes. With the Mac awake, both recipes passed on their own (729 and 100), and again in the run above. No timeout was changed.

**Not run:** `just secrets`, as pre-commit, Go and gitleaks aren't installed here; and the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The second person is the 4CE Administrator, one of the demo's own people, made a Reviewer at the start of step 3. The gate names the Reviewer as the one who approves, and the queue lists the work as theirs to decide only with that role. The fake doesn't check the role when a decision is made (the server will), so without it an Admin could still approve, against what the gate says.
- The role is given during the demo, not seeded: a reload resets the demo, and the users screen is part of the second person's story (web-screens.md: users are the precondition for demo steps 3 and 4).
- Locks hold at sign-in: once the demo signs in as its own people, the Lock dialog's "They won't be able to sign in until unlocked" can be tried on stage, so the fake keeps it. A refused sign-in leaves no one signed in.
- Sign-up refuses an email that has an account: keeping accounts across sign-out would otherwise let sign-up make a second person with the same email. A real server refuses it too.
- Signing in takes a person's whole record: when they joined, their picture and their status come back with them. A new person's join date is when they first signed in.

## Known limits and follow-ups

- Any password signs in as the person with that email, in the demo build only, as before: the fake drops passwords unread.
- A reload still resets the demo, the Reviewer role and the signed-in person included.
- Pack Studio's browser test still stops at the author's refused approval; a second person's approval is in its unit tests. The same sign-in could carry it on.
- Seen while checking this, not changed here: the approval queue's Pack column names Core@1.0.0 for a run asked under Batch checks, because the fake's queue always names the core pack.
