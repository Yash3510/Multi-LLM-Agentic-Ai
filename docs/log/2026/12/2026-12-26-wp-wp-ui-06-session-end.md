---
title: "apps/web: the session ending, with the return path"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-UI-06-session-end
pr: null
work_package: WP-UI-06
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: the session ending, with the return path

## What changed

- **Signing in comes back to the page asked for** ([WP-UI-06, part 5](../../../architecture/frontend.md#wp-ui-06-part-5-the-session-ending-with-the-return-path)): someone signed out on a protected address goes to `/auth?return=` and lands on that address after signing in. Only an address inside the app is followed; anything else leads home.
- **A session that changes under an open screen moves the person.** An admin call refused with `not_authenticated`, `approval_pending` or `forbidden` dispatches `change` on `sessionEvents` (`$lib/data`), and the root layout runs its load again: an ended session goes to sign-in, a waiting account to `/waiting`, and someone no longer an Admin is moved off an admin page.
- **A demo build changes only in the return path:** its source never dispatches `change`.

## Why

WP-UI-06, part 5: connecting the web app to the accounts server. Until now a session that ended left the open screen as it was, with only the server's message, and signing in always led home. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/auth/` (`return-path.ts`, `return-path.test.ts`, `+page.svelte`, `auth-page.test.ts`) | the return path |
| `apps/web/src/routes/` (`+layout.ts`, `+layout.svelte`, `layout.test.ts`) | keeping the address asked for; loading again on `change` |
| `apps/web/src/lib/data/` (`server.ts`, `server.test.ts`, `index.ts`) | `sessionEvents` |
| `apps/web/e2e/` (`session-end.spec.ts`, `sign-in.spec.ts`), `apps/web/playwright.config.ts` | both against a real server |
| `docs/architecture/` (`frontend`, `web-data-contract`, `web-screens`, `api`), `docs/adr/` (0046 and the index), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-15-sign-up-switch` at `256f01d5`.

Tests before the code they test:

- `npm --prefix apps/web run test -- src/routes`: failed, with the return-path module missing, the redirect still plain `/auth` and `goto` still `/`.
- `server.test.ts`: 6 new cases failed, with no `sessionEvents`.
- The other spellings of the sign-in page, added after the review: 5 cases failed.

Break checks, each restored afterwards:

- Without the layout's listener on `sessionEvents`, `e2e/session-end.spec.ts` fails: the page stays on `/admin/users/access`.
- Without the `//` guard the `/.//x.test` case fails; without the origin check, 6 other-host cases fail.
- With the sign-in page compared by `url.pathname` alone, 4 cases fail.

Then, at `e1a9d3b9`, the recipes of `just check`, the web ones as below:

- `lint`: 323 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 1010 passed, 112 deselected; the deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run. The branch changes no server code.
- `web-e2e`: 119 passed in 2.7 min (54 desktop, 54 tablet, 8 server, 3 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1592 files, 0 errors, 0 warnings; Vitest 122 files, 827 tests passed; the web tools' tests 3 files, 21 passed.

The branch adds no new or restyled screen, so none was looked at again in light and dark. The commit after `e1a9d3b9` adds only this entry and its index row.

## Decisions

- [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), amended: `sessionEvents` is the data layer's signal to the whole app that the session changed, for the frontend owner to accept or reshape. Point 5 of the same ADR (`server.ts` writes its shapes by hand) is why this doesn't wait for the generated client (WP-UI-05, part 2).
- **The return path travels in the address,** as `?return=`. [Web screens](../../../architecture/web-screens.md) had it kept in memory and never in the URL query; the owner approved the change with the plan for these branches, and the page says so now.
- **A path that begins `//` is refused** even on the app's own origin: `/.//x.test` parses to such a path, which would be opened as another host's address.
- **Signed out on `/` or `/waiting` leads to plain `/auth`:** neither is anywhere to come back to.
- **Reviewed before it was pushed.** The review found one bug: a return path of `/auth/` or `/%61uth` opened the sign-in page again after signing in (`7e9ef387`). It also found four places where a doc or comment said too little, too much or ran long, all closed (`6f7bce0b`, `afaf3639`, `3f5d2590`, `e1a9d3b9`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-06-part-5-the-session-ending-with-the-return-path) (part 5), the [web data contract](../../../architecture/web-data-contract.md) (`sessionEvents`), [web screens](../../../architecture/web-screens.md) (sign-in), [the API](../../../architecture/api.md) (connecting the web app), [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md) and its index, [state](../../../state.md) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- Nothing watches the clock: an ended session is noticed on opening a screen of another route, reloading or having an admin call refused. There is no banner before a session expires.
- A settings dialog open on an admin panel stays open when its person stops being an Admin on a screen they may still use.
- The verification page's "Sign in" link carries no return path.
- The no-access and error pages of WP-UI-06 are not built.
- With no pull request, CI (Linux and macOS) has not run this.
