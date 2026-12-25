---
title: "apps/web: first-run setup on the server"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-UI-06-first-run
pr: null
work_package: WP-UI-06
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: first-run setup on the server

## What changed

- **On a server with no account, `/auth` makes the first one** ([WP-UI-06, part 3](../../../architecture/frontend.md#wp-ui-06-part-3-first-run-setup-on-the-server)). A dev build takes `setupStatus()` from `GET /api/setup` and `createFirstAccount` from `POST /api/setup`.
- **The first-account form asks for the setup code** the server printed, first and focused, and says where to find it. A blank code is named and nothing is sent.
- **A refusal about one field marks that field:** the setup code, name, email or password. Any other refusal marks the password.
- **`setup_done`,** when someone else set the server up first, switches the page to sign-in with the server's message still shown. A server that can't be asked for its state leaves sign-in showing; before, that was an unhandled rejection.
- **In dark mode the line under the heading takes a lighter grey,** as it was hard to read once it had to say where the code is.

## Why

WP-UI-06, part 3: connecting the web app to the accounts server. A fresh server has no account, and until now the web app's dev build couldn't make one; only the command line could. [ADR-0048](../../../adr/0048-managing-accounts.md), point 1, has the first account made with the server's setup code. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`types.ts`, `server.ts`, `server.test.ts`, `index.ts`, `source.ts`, `source.test.ts`) | the two setup calls, their refusals, `ServerError` exported |
| `apps/web/src/lib/ui/components/` (`SignInForm.svelte`, `sign-in.test.ts`) | the setup code field and which field a refusal marks |
| `apps/web/src/routes/auth/` (`+page.svelte`, `auth-page.test.ts`) | the code handed on, `setup_done`, an unreachable server |
| `apps/web/e2e/first-run.spec.ts` | setting the empty server up in the browser |
| `docs/architecture/` (`frontend`, `web-data-contract`, `web-screens`, `design-system`, `api`), `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-06-first-run-e2e` at `3e45dcd9`.

Tests first, each file before the code it tests:

- `server.test.ts`: 13 failed and 13 passed (the server source still refused setup).
- `sign-in.test.ts`: 5 failed and 7 passed (no "Setup code" field).
- `auth-page.test.ts`: 2 failed and 1 passed, with 1 unhandled rejection (the unreachable server).

Break checks, each restored afterwards:

- `weak_password` sent to the email field: 1 failed, 25 passed. No CSRF header on setup: 1 failed, 25 passed.
- The switch to sign-in on `setup_done` removed: 1 failed, 2 passed.
- The name field left out of the fields the form marks: 1 failed, 12 passed.
- `setup_code_wrong` left out of the field table: the browser test failed, as the code field was not marked.

Then every recipe of `just check` at `147fd75f`, the web ones as below:

- `lint`: 318 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the branch's history) pass.
- `test`: 1010 passed, 111 deselected; the deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run, as this branch changes no server code.
- `web-e2e`: 114 passed in 2.3 min (54 desktop, 54 tablet, 4 server, 2 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1586 files, 0 errors, 0 warnings; Vitest 120 files, 768 tests passed; the web tools' tests 3 files, 21 passed.

The first-account form was looked at in light and dark. The commit after `147fd75f` changes only docs: this entry, the log index and the part's link to it.

## Decisions

- No new ADR. [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, point 1: the setup code. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5: `server.ts` writes its shapes by hand, so this doesn't wait for the generated client (WP-UI-05, part 2).
- **The part is put under WP-UI-06 by inference:** first-run setup is how the first person gets to sign in.
- **`createFirstAccount` takes the code last,** so the fake source is unchanged, and the form hands a code on in first-account mode only.
- **The code stays in the form after a refusal,** while the password is cleared, so it needn't be typed again.
- **Reviewed before it was pushed.** The review found one important thing: the data contract said the code is treated as the password is, though the form keeps it after a refusal (`76b8ff62`). Smaller gaps were closed too: no test for the CSRF header on setup (`579c5073`) or for marking the name field (`ab927d94`), two comments that left first-run setup out (`92b9359c`), and the card's untranslated words, now named in the part (`147fd75f`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-06-part-3-first-run-setup-on-the-server) (part 3), the [web data contract](../../../architecture/web-data-contract.md) (the two setup calls, the setup code), [web screens](../../../architecture/web-screens.md) (`/auth`), the [design system](../../../architecture/design-system.md) (the first-account form), [the API](../../../architecture/api.md) (connecting the web app) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- Sign-up isn't connected: in a dev build `signUp` still refuses, and the server's `sign_up` isn't carried to the page. Both come with part 4.
- The sign-in card's words, the new ones included, are English in every language; they are not in the message catalogues.
- The branch is about 500 changed lines with its tests, docs and this entry, over the near 400 asked for.
- With no pull request, CI (Linux and macOS) has not run this.
