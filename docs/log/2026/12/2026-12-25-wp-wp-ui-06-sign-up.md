---
title: "apps/web: sign-up on the server"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-UI-06-sign-up
pr: null
work_package: WP-UI-06
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: sign-up on the server

## What changed

- **A person can ask for an account from `/auth`** ([WP-UI-06, part 4](../../../architecture/frontend.md#wp-ui-06-part-4-sign-up-on-the-server)). A dev build takes `signUp` from `POST /api/auth/signup`; before, it refused. The new account is `pending`, signed in, and lands on `/waiting`.
- **"Create an account" shows where the server takes sign-ups:** `setupStatus()` now carries `signUp`, from the server's `sign_up`. The card had the sign-up form already, but the page never offered it.
- **A refusal about one field marks that field,** by the same table as first-run setup.
- **A refusal about the whole form moves the page:** `signup_closed` goes back to sign-in without the link, and `setup_needed` turns to the first-account form and marks the setup code. The server's message stays shown.
- **Switching between the forms by the link clears the last message.**
- **In dark mode the link to the other form and the question before it take lighter inks,** so both can be read.
- **A demo build doesn't change:** the fake source answers `signUp: false`.

## Why

WP-UI-06, part 4: connecting the web app to the accounts server. After first-run setup, the only way to add a person was the command line. [ADR-0048](../../../adr/0048-managing-accounts.md), points 5 and 6, lets a person sign up and wait for an Admin's approval. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`types.ts`, `server.ts`, `server.test.ts`, `fake.ts`, `source.ts`, `source.test.ts`, `index.ts`) | the sign-up call, `signUp` in the setup state, the fake's answer |
| `apps/web/src/lib/ui/components/` (`SignInForm.svelte`, `sign-in.test.ts`) | the cleared message, the dark-mode inks |
| `apps/web/src/routes/auth/` (`+page.svelte`, `auth-page.test.ts`) | the offer, `signup_closed`, `setup_needed` |
| `apps/web/e2e/sign-up.spec.ts`, `apps/web/playwright.config.ts` | signing up in the browser |
| `apps/web/README.md` | what comes from the server |
| `docs/architecture/` (`frontend`, `web-data-contract`, `web-screens`, `design-system`, `api`), `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-06-first-run` at `4db8ffae`.

Tests before the code they test:

- `server.test.ts`: 5 failed (the server source refused sign-up, and the setup state had no `signUp`).
- `auth-page.test.ts` and `sign-in.test.ts`: 5 failed before the page and form changes.
- The marked setup code after `setup_needed`: its test failed, as the field was not marked.

Break checks, each restored afterwards:

- The page no longer withdrawing the offer on `signup_closed`: 1 test failed.
- Four changes at once (no CSRF header on making an account, the offer always shown, no switch on `setup_needed`, the link keeping the message): 5 tests failed, each on one of the changes.

Then, at `3181d877`, the recipes of `just check`, the web ones as below:

- `lint`: 319 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the branch's history) pass.
- `test`: 1010 passed, 111 deselected; the deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run, as this branch changes no server code.
- `web-e2e`: 115 passed in 2.3 min (54 desktop, 54 tablet, 5 server, 2 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1587 files, 0 errors, 0 warnings; Vitest 120 files, 777 tests passed; the web tools' tests 3 files, 21 passed.

Sign-in with the link and the sign-up form were looked at in light and dark. The commit after `3181d877` changes only docs: this entry, the log index and the part's link to it.

## Decisions

- No new ADR. [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, points 5 and 6: sign-up and approval. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5: `server.ts` writes its shapes by hand, so this doesn't wait for the generated client (WP-UI-05, part 2).
- **The part is put under WP-UI-06 by inference:** sign-up is the other way a person gets to sign in.
- **First-run setup and sign-up share one helper** in `server.ts`, so both send the CSRF header and read refusals the same way.
- **Two things the plan didn't ask for:** the link clears the last message, which was about the other form, and takes lighter inks in dark mode.
- **Reviewed before it was pushed.** The review found nothing important and two small things, both closed: the part's list of docs left out the web README (`3181d877`), and a `setup_needed` refusal marked the password, not the setup code (`0d4517f3`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-06-part-4-sign-up-on-the-server) (part 4), the [web data contract](../../../architecture/web-data-contract.md) (the setup state and sign-up), [web screens](../../../architecture/web-screens.md) (`/auth`), the [design system](../../../architecture/design-system.md) (the sign-up form), [the API](../../../architecture/api.md) (connecting the web app), `apps/web/README.md` and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- Approving a new account in the web app comes with WP-UI-15, part 3; until then it is done from the command line.
- The Admin's sign-up switch isn't in the web app yet (WP-UI-15, part 4).
- The sign-in card's words are English in every language; they are not in the message catalogues.
- With no pull request, CI (Linux and macOS) has not run this.
