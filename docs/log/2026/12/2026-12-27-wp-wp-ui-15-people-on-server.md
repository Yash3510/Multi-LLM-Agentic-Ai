---
title: "apps/web: people and each person's own roles from the server"
type: log
status: implemented
owner: R3
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-UI-15-people-on-server
pr: null
work_package: WP-UI-15
author: Pranay Munj
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: people and each person's own roles from the server

## What changed

- **The two lines of web work are one.** `wp/WP-UI-09-collections-on-server` (`8f70aaa4`), the top of the project lead's web branches (accounts, base models and collections from the server), is merged into the finished Knowledge and Skills work (`a3f4d9b6`), which has been on `4ce-core` since `5c7b6c59`. Six files conflicted, each settled by keeping both sides: the new-model page asks for its base models late, as the server work does, and offers approved skills only, as the Skills work does.
- **People's Overview lists the server's accounts** in a dev build ([WP-UI-15, part 5](../../../architecture/frontend.md#wp-ui-15-part-5-people-and-each-persons-own-roles-from-the-server)), with when each last signed in. Adding, editing and deleting someone say they aren't on the server and send nothing. Nobody made up is listed any more.
- **Each person gets what their own roles allow.** The admin pages' guard and the checks of the screens still on stand-in data ask the server for the signed-in person's roles. A Skill Approver on the server is now one to the app.
- **A refused people list says why** on Overview and in a group's Users tab. Overview used to stay at "Loading…" for ever.
- **The People tables keep to the page.** A long email ran over the next column, and both tables widened the page: at 820 px, by 31 px on Overview and 412 px on Access roles.
- **[The routes the next screens need](../../../architecture/frontend.md#routes-the-next-screens-need)** are one list for the backend owner, chat and runs first.
- **The fix for two gaps found on the way is merged in** from a branch of its own ([log](2026-12-27-fix-wp-ui-15-outside-images-and-namesakes.md)): an answer loads nothing from another host, and the Access roles tab's dialogs give the person's email.

## Why

Knowledge and Skills were built from `3536a078` while accounts were connected to the server on another stack, so neither had the other. The trial merge of 2026-12-27 showed two gaps between them: a Skill Approver was sent home from Skills, and Overview listed stand-in people beside Access roles' real ones ([log](2026-12-27-docs-wp-sk-05-state.md#how-it-was-verified)). The frontend owner approved this plan the same day: join them on one branch, connect both, write down what the next screens need, merge nothing. No pull request, as the owner asked (2026-11-30).

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`server.ts`, `source.ts`, `fake.ts`, `types.ts` and tests) | the people list and a person's own roles from the server; the stand-in data's checks go by given roles |
| `apps/web/src/lib/ui/` (`ago.ts`, `components/PeopleList.svelte`, `GroupEditor.svelte`, `AccessList.svelte` and tests) | the last sign-in; a refused list or change; the tables' width |
| `apps/web/src/routes/admin/` (`+layout.ts`, `users/[tab]/`) | the guard passes its `fetch`; tabs without counts when the list is refused |
| `apps/web/e2e/` (`account.ts`, `server.ts`, `people-server.spec.ts`), `apps/web/playwright.config.ts` | a Skill Approver among the test accounts, and the browser tests |
| `docs/architecture/` (`frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `api.md`), `docs/adr/` (`0046-…`, `README.md`), `docs/state.md`, `docs/log/README.md` | the docs |

The merge's six conflicts: `+page.svelte` and `+page.ts` of the new-model page, `frontend.md`, `web-data-contract.md`, `docs/state.md` and the log's index.

## How it was verified

On macOS (arm64), Node 24.21.0. `just` isn't installed here, so each recipe of `just check` was run directly.

- **The merge alone** (`befad00f`): all 18 recipes exit 0. pytest 1,420 passed, 125 deselected (the PostgreSQL, Redis and MinIO tests, which have CI jobs of their own); 137 files, 962 unit tests; the web tools' 21; 135 browser tests, some against a real `fource-server`.
- **A person's own roles, tests first** (`eb6c5566`): `npx vitest run src/lib/data/server.test.ts src/lib/data/source.test.ts src/lib/data/fake.test.ts`: 4 failed, 187 passed. With the code (`65e83feb`): 137 files, 965 unit tests passed.
- **People, tests first** (`42f27b5f`): the same command with `server.test.ts`, `source.test.ts`, `ago.test.ts`, `people-view.test.ts`, `groups-view.test.ts` and `people-page.test.ts`: 12 failed, 92 passed, with 8 unhandled refusals. With the code (`f9779a9e`): 138 files, 976 passed.
- **Against a real server:** `npx playwright test people-server approve waiting verify-signed-out --project=server`: 5 passed (33.7s). Then the long email, without its fix: 1 failed (the email ended at 629.7 px, its column at 487.4), 2 passed; with it (`135fa322`): 3 passed (36.8s).
- svelte-check 0 errors, 0 warnings, and ESLint and Prettier clean on the changed files, at each step.
- **The first full check** (`a0d371c2`): 17 of 18 recipes, with 1 of 138 browser tests failed. `sign-up.spec.ts` signs up a Katherine Johnson on the same server, the seeded Skill Approver had that name too, and the tests find a person by name. `npx playwright test sign-up people-server --project=server --workers=2`: 1 failed, 3 passed; with the account renamed (`bd09ab88`), 4 passed. The long-email test still fails without its fix (631.4 px, the column at 486.8).
- **The whole branch** (`bd09ab88`; only this entry and one sentence of the frontend page changed after it): all 18 recipes exit 0. pytest 1,420 passed, 125 deselected; 138 files, 976 unit tests; the web tools' 21; 138 browser tests, and the `server` project's 13 again one and two at a time, as the CI machines run them. `gitleaks` isn't installed here, so `just secrets` first runs in CI.
- **With the fix for the two gaps merged in** (`e7ba345c`; only this entry changed after it). Five docs pages conflicted, each settled by keeping both sides; no code did. All 18 recipes exit 0: pytest 1,420 passed, 125 deselected; 138 files, 981 unit tests; the web tools' 21; 140 browser tests.

**By hand, in Chromium,** on a real server with a new database and seven made-up accounts:

- Overview lists the seven and nobody else, one with no name by its email; it sorts and searches; adding, importing, editing and deleting are each refused with their reason, and nothing changes.
- A Skill Approver opens Skills, approves a skill and is sent home from People. An Admin sees no Approve and no Pack Studio until they give themselves the roles, then both. An Author is sent home from the admin pages.
- Signing out in another tab sends the open page to sign-in, with the address to come back to. With the server stopped, Overview says "Can't reach the 4CE server. Check that it's running, then try again."
- **The page's width,** before the fix: 31 px too wide at 820 px and 419 at 390 on Overview; 138 at 1280 and 412 at 820 on Access roles. After it, both fit at 1280 (light and dark), 820 and 390.
- **Two people of one name,** with the fix merged in, on a real server with two accounts called Priya Nair: Edit roles gave the second one's email, the role went to that account and not to the other, and Lock named the same email before the server's refusal.

## Decisions

- **The stand-in data asks who the person really is** ([ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), amendment, proposed). Without it, Skills, approvals and Pack Studio would let everyone act as the stand-in person. Only the roles cross over; what those screens record still names the stand-in person.
- **`myAccessRoles` never announces a changed session,** as the other session calls don't: the root layout's load follows that announcement, and would start another.
- **"Signed in", not "last active".** The server keeps the last sign-in only, so the list says that, and shows nobody as online.
- **A change the server can't make is refused, with what to do instead,** as Lock was: nothing is kept in the page that would be gone on reload. People are never deleted (ADR-0048, point 12).
- **The routes are proposals.** They are on the frontend page because its own rule puts contract changes there. The largest one to agree: a chat is its runs in order, so the server keeps no messages of its own.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-15-part-5-people-and-each-persons-own-roles-from-the-server) (part 5 and the routes), the [web data contract](../../../architecture/web-data-contract.md), [web screens](../../../architecture/web-screens.md) (built so far), the [design system](../../../architecture/design-system.md) (a table's width; the people list), the [API](../../../architecture/api.md#connecting-the-web-app), [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), the [state](../../../state.md) and the [work log](../../README.md).

## Known limits and follow-ups

- **This branch carries the project lead's unmerged work:** 44 branches (accounts, the model gateway, collections and uploads, and the web branches on them). It merges after them, or brings them all in with it, if he agrees. No server code differs from his. It merges into `4ce-core` (`5c7b6c59`) with no conflict, and with his newest ingest branch (`wp/WP-KN-01-pdf`, `799c58f2`) only the log's index conflicts, by a row each.
- **Groups are still stand-in:** a skill approved for a group isn't offered to its real members, and a group's list of people is real while the group is not.
- **Stand-in screens still name the stand-in person:** a skill anyone approves reads "Approved by Asha Rao", so "someone else must approve" can't be tried with two real people.
- **A person's Chats and Preview Access** show stand-in answers.
- **A session that ends** while a stand-in screen is open: its next action says a role is needed, until the page changes and the app asks the session again.
- **The console warns** "Loading /api/auth/session using `window.fetch`" when Skills, Approvals or Pack Studio load in a dev build, because the stand-in data's calls take no `fetch`. It goes when those screens move to the server.
- **On stand-in data anyone may release an ordinary run:** only a higher role is checked. It was so before this branch, and the server must check it.
- **After a change, the line above the Access roles table** gives the person's name alone; the dialogs before it give the email.
- **Found, not changed here:** the ledger page is 94 px wider than a tablet, and a CSV import that ends in an empty line counts it as a bad row.
- The [open questions on the routes](../../../architecture/frontend.md#to-settle), who may ask first among them, are for R1 and the owner.
