---
title: "apps/web: the waiting page"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-UI-06-waiting-page
pr: null
work_package: WP-UI-06
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: the waiting page

## What changed

- **The server source calls an account with no role `pending`** ([WP-UI-06, part 2](../../../architecture/frontend.md#wp-ui-06-part-2-the-waiting-page)). The Admin role is still `admin` and any other role `user`.
- **The root load keeps a pending person on `/waiting`,** apart from the pages open to anyone, and asks for no chat list for them. Anyone else who asks for `/waiting` goes to `/`, someone signed out to `/auth`.
- **`/waiting`** is a new page outside the app shell: "Waiting for approval", one line on what is awaited, "Check again", which reruns the root load, and "Sign out". The strings are in English and Hindi.
- **The verification page** gives a pending account what it gives someone signed out, outside the app shell and without the run, subject or approver, and without the offer to sign in.
- **Browser-test set-up:** the throwaway server gets a third account, with no role, and `waiting.spec.ts` joins the `server` project.

## Why

WP-UI-06, part 2: connecting the web app to the accounts server. That server refuses an account with no role everything but its session and sign-out ([ADR-0048](../../../adr/0048-managing-accounts.md), point 6), so the app needs a place to put it. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`server.ts`, `server.test.ts`) | no role is `pending` |
| `apps/web/src/routes/` (`+layout.ts`, `+layout.svelte`, `layout.test.ts`) | where a pending person goes, and the page without the shell |
| `apps/web/src/routes/waiting/+page.svelte`, `apps/web/src/lib/i18n/messages/` (`en.json`, `hi.json`) | the page and its words |
| `apps/web/src/routes/verify/[fingerprint]/` (`+page.svelte`, `+page.ts`, `verify.test.ts`) | a pending person sees the signed-out view |
| `apps/web/e2e/` (`account.ts`, `server.ts`, `waiting.spec.ts`), `apps/web/playwright.config.ts` | the waiting account and the browser test |
| `docs/architecture/` (`frontend`, `web-screens`, `web-data-contract`, `api`), `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-06-accounts-base` at `fa3cacdc`.

Tests first:

- `server.test.ts` and the new `layout.test.ts`, without the code: 3 failed and 12 passed (`role` was `user`, and nothing redirected).
- `verify.test.ts`'s new case, without the change to the verification page: 1 failed (the ledger link was shown to a pending person) and 6 passed.
- With the code, the three files: 22 passed.
- Break checks of `waiting.spec.ts`: it failed with the pending redirect taken out of `+layout.ts`, and again with the app shell put back around the verification page for a pending account.

Then every recipe of `just check` at `efec7377`, the web ones as below:

- `lint`: 316 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the branch's history) pass.
- `test`: 1010 passed, 111 deselected; the deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run, as this branch changes no server code.
- `web-e2e`: 112 passed in 2.0 min (54 desktop, 54 tablet, 4 server). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1584 files, 0 errors, 0 warnings; Vitest 119 files, 746 tests passed; the web tools' tests 3 files, 21 passed.

A throwaway browser test, not kept: a waiting account that was given the Viewer role through `PATCH /api/admin/users/{user_id}` got into the app on "Check again", and keyboard focus showed on both buttons. The page was looked at in light and dark.

The commit after `efec7377` changes only docs: this entry, the log index and the part's link to it. At the tip, `tools/docs_check.py --base fa3cacdc` passes with the rules CI applies to a branch.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, point 6: a waiting account gets no app. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5: `server.ts` writes its shapes by hand, so this doesn't wait for the generated client (WP-UI-05, part 2).
- **The part is put under WP-UI-06 by inference:** the rest of that package names the no-access pages.
- **A waiting account gets the signed-out verification page.** The page is open to anyone, so it still opens, but with no app around it and no more on it than someone signed out gets.
- **Reviewed before it was pushed.** The review found nothing important. Three small gaps were closed: a test for the shell and the sign-in offer on the verification page (`7be692db`), a note that a demo build sends a fake person with the pending role to `/waiting` too (`388d8c1f`), and comments and contract rows that named only someone signed out (`efec7377`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-06-part-2-the-waiting-page) (part 2), [web screens](../../../architecture/web-screens.md) (`/waiting`; the verification page), the [web data contract](../../../architecture/web-data-contract.md) (`pending`, the session calls, `verifyRelease`), [the API](../../../architecture/api.md) (connecting the web app) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- Approving an account in the web app comes with WP-UI-15, part 3, and sign-up with part 4 of this package. Until then an account is added or approved on the server.
- The page doesn't notice on its own that the account was approved; "Check again" asks.
- The routing only decides which screen shows. What a waiting account may do is the server's to refuse.
