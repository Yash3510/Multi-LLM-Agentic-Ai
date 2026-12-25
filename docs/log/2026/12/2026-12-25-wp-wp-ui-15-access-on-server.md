---
title: "apps/web: access roles and approval on the server"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: wp/WP-UI-15-access-on-server
pr: null
work_package: WP-UI-15
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: access roles and approval on the server

## What changed

- **The Access roles tab (`/admin/users/access`) shows the server's accounts in a dev build** ([WP-UI-15, part 3](../../../architecture/frontend.md#wp-ui-15-part-3-access-roles-and-approval-on-the-server)): `listAccess` reads `GET /api/admin/users` and `setAccessRoles` sends `PATCH /api/admin/users/{id}`.
- **An Admin can approve a waiting account there.** A person with no role reads as "Waiting for approval"; giving them a role lets them in.
- **A saved change names its ledger entry only when one was written.** Saving the roles a person already holds sends nothing and says nothing was recorded.
- **A refused list or change shows the server's message.** After a refused change the list is read again.
- **Lock is refused without a request,** as it has no endpoint yet.
- **A demo build keeps the stand-in people.**
- **The branch starts by merging the backend's [ledger entry number](2026-12-25-wp-wp-id-02-role-change-entry.md)** (`5711628d`; the one conflict was `docs/log/README.md`).

## Why

WP-UI-15, part 3: connecting the web app to the accounts server. Until now a waiting account could only be approved from the command line. [ADR-0048](../../../adr/0048-managing-accounts.md), points 6 and 9. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`types.ts`, `server.ts`, `server.test.ts`, `source.ts`, `source.test.ts`, `index.ts`) | the three access calls, an optional ledger number, the role a `forbidden` refusal names |
| `apps/web/src/lib/ui/components/` (`AccessList.svelte`, `access-list.test.ts`) | waiting for approval, the unchanged save, refusals |
| `apps/web/e2e/approve.spec.ts`, `apps/web/playwright.config.ts` | approving a sign-up in the browser |
| `apps/web/README.md` | what comes from the server |
| `docs/architecture/` (`frontend`, `web-data-contract`, `web-screens`, `design-system`, `api`), `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-06-sign-up` at `d9956d52`.

Tests before the code they test:

- `server.test.ts` and `source.test.ts`: 8 failed.
- `access-list.test.ts`: 5 failed.
- `e2e/approve.spec.ts` came after the code. Its first run failed because its `Viewer` locator also matched `Reviewer`; with an exact match it passed.

Break checks, each restored afterwards:

- The mapping of a `null` ledger number and of a locked person changed: 2 tests failed.
- The comparison of unchanged roles changed: 1 test failed.
- The list no longer read again after a refused change: 1 test failed.
- The refusal shown before that re-read, not after: the added test failed.

Then, at `0d5375ba`, the recipes of `just check`, the web ones as below:

- `lint`: 321 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 1010 passed, 112 deselected; the deselected ones are the PostgreSQL tests, run apart (below), and the Redis and MinIO tests, which did not run.
- `pytest -m postgres`, as the branch merges server code: 59 passed, 1063 deselected in 51 s on a local PostgreSQL, with the local plugin that sets the event loop psycopg needs on Windows.
- `web-e2e`: 116 passed in 2.2 min (54 desktop, 54 tablet, 6 server, 2 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1588 files, 0 errors, 0 warnings; Vitest 120 files, 791 tests passed; the web tools' tests 3 files, 21 passed.

The Access roles tab was looked at in light and dark. The commits after `0d5375ba` change only docs: this entry, the log index and the part's link to it.

`tools/docs_check.py --base d9956d52`, the branch below, fails on one rule: it finds two work-log entries, this one and the one the merged backend branch brings. Against the merge, which holds both branches below (`--base 5711628d`), it passes with the rules CI applies to a branch.

## Decisions

- No new ADR. [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, points 6 and 9: approval and role changes. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5: `server.ts` writes its shapes by hand, so this doesn't wait for the generated client (WP-UI-05, part 2).
- **The server returns the ledger entry's number** (the owner, 2026-12-25), so the tab names the real entry.
- **Only Access roles goes to the server.** People's Overview and Groups stay stand-in until there are endpoints for them.
- **Reviewed before it was pushed.** The review found nothing important and four small things, all closed: no test held the order of the re-read and the refusal (`5f191729`); the data contract gave the fake's default roles as if they were the server's too (`6235be2f`); the part's size was out of date (`0d5375ba`); and the two new strings are not translated, which the part now says (`590970fd`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-15-part-3-access-roles-and-approval-on-the-server) (part 3), the [web data contract](../../../architecture/web-data-contract.md) (the access calls), [web screens](../../../architecture/web-screens.md) (`/admin/users/access`), the [design system](../../../architecture/design-system.md) (the access list), [the API](../../../architecture/api.md) (connecting the web app), `apps/web/README.md` and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- In a dev build the question before Lock still names a `config.change` entry, and the lock is then refused.
- The count beside People's Overview is of the stand-in people, while Access roles lists the real accounts.
- Pack Studio's roles can't be given in a dev build: its role checks are of the stand-in person.
- The tab's words are English in every language.
- A session that ends while the tab is open is left to WP-UI-06, part 5, and the Admin's sign-up switch to WP-UI-15, part 4.
- The branch's own changes are about 500 lines, over the planned 400; it was not split.
- With no pull request, CI (Linux and macOS) has not run this.
