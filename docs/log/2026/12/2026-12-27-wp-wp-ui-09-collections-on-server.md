---
title: "apps/web: collections and uploads from the server"
type: log
status: implemented
owner: R1
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-UI-09-collections-on-server
pr: null
work_package: WP-UI-09
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: collections and uploads from the server

## What changed

- **A dev build keeps real collections and real files** ([WP-UI-09, part 7](../../../architecture/frontend.md#wp-ui-09-part-7-collections-and-uploads-from-the-server)): the two Knowledge screens list, create, view and upload on the server ([the API](../../../architecture/api.md#collections)). The model editor's Knowledge picker lists the server's collections too.
- **A watch reads again 2 seconds after each answer** and gives only what changed, as the server has no stream route.
- **Refusals show where they happen:** a taken or unusable name on the name field, and a refused kind, size or permission on the file card with the server's message.
- **A read document can show "Parsed".** Nothing on the server reads an upload yet, so it stays "Scanning…" until part 8.
- **The demo build follows the server's two rules:** every approved account may create a collection, and the list is by name.
- **The dev proxy sends the server its own name as `Host`** and keeps the answer to an upload refused before its body is read. Without the second, a file over the cap showed "Can't reach the 4CE server".
- **The branch starts by merging the backend's [upload branch](2026-12-27-wp-wp-kn-01-upload.md)** (`wp/WP-KN-01-upload` at `89ddb89b`; the one conflict was `docs/log/README.md`).

## Why

WP-UI-09, part 7: connecting the Knowledge screens to the ingest server, stacked on [part 6](2026-12-26-wp-wp-ui-09-models-on-server.md). The owner's decisions of 2026-12-26: the web is connected as each backend part lands, a document that is read shows `parsed` until it is indexed, and any approved account creates collections and owns them. The backend stream built it at the owner's direction, for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`server.ts`, `server.test.ts`, `source.ts`, `source.test.ts`, `types.ts`, `fake.ts`, `fake.test.ts`, `index.ts`) | the five calls, the `parsed` state, the fake's two rules |
| `apps/web/src/routes/knowledge/` (both pages, `collection.test.ts`) | who may create, the "Parsed" card |
| `apps/web/src/routes/workspace/[tab]/create/` (`+page.ts`, `create-load.test.ts`) | the load passes its own `fetch` |
| `apps/web/vite.config.ts`, `apps/web/src/dev-proxy.test.ts` | the proxy's two fixes and the `Host` test |
| `apps/web/e2e/` (`knowledge-server.spec.ts`, `knowledge.spec.ts`, `server.ts`), `apps/web/playwright.config.ts` | the browser test against a real server |
| `apps/web/README.md` | what comes from the server |
| `docs/architecture/` (`frontend`, `web-data-contract`, `web-screens`, `api`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

The paths the merge brought are in the merged branches' own entries.

## How it was verified

On Windows 11, Node 26.13.1. The merge commit is `7f0d78eb`, on `wp/WP-UI-09-models-on-server` at `9b330eb4`.

Tests before the code they test:

- Reading and creating (`server.test.ts`): 9 failed (`serverKnowledge` didn't exist).
- Uploading (`server.test.ts`, `source.test.ts`): 6 failed.
- A parsed document (`collection.test.ts`): 1 failed.
- The demo's rules for who may create and the order (`fake.test.ts`): 2 failed. Two older tests there held the previous rule and order, and were rewritten.
- A load's own `fetch` (`server.test.ts`): 1 failed.
- The proxy's `Host` (`dev-proxy.test.ts`): failed, as the target got the dev server's name.
- `e2e/knowledge-server.spec.ts`, written before the proxy fix: it failed on the 2 MiB upload with "Can't reach the 4CE server".

Break checks, each restored afterwards:

- With every read given to the screen, changed or not, the polling test failed.
- With the fake's old rule for who may create, 1 fake test failed.
- Without `serverKnowledge()` in `source.ts`, the browser test failed: a second collection of the same name was accepted.
- With the new-model load asking for collections without its `fetch`, its test failed.

Then, at `5dfc361b`, the recipes of `just check`, the web ones as below:

- `lint`: 396 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` (81 components, 5 bundled services) and `secrets` pass.
- `test`: 1420 passed, 125 deselected; the deselected ones need PostgreSQL, Redis, MinIO or a model server.
- `web-e2e`: 121 passed in 2.1 min (54 desktop, 54 tablet, 10 server, 3 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1601 files, 0 errors, 0 warnings; Vitest 128 files, 866 tests passed; the web tools' tests 3 files, 21 passed.

The PostgreSQL tests (`pytest -m postgres`, against the local PostgreSQL 18 cluster), since the branch merges server code:

- At `7f0d78eb`, the merge, on 2026-12-27: 62 passed, 1 failed. Run again: 62 passed, 1 failed. Both times it was `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, with `['done', 'queued'] == ['done']`.
- At `5dfc361b`: 63 passed, 1482 deselected.

That test is known to fail on some runs for a reason outside this work ([part 6's entry](2026-12-26-wp-wp-ui-09-models-on-server.md#how-it-was-verified)); the merge changes nothing in `core/jobs` or the worker. Its fix is on `fix/WP-F-07-recurring-occurrence-race`, which this branch doesn't hold.

The docs check ran with `--base 7f0d78eb`, the merge commit, so that only this branch's own entry counts, not the merged branches'. `tools/repo_check.py --commits 7f0d78eb..HEAD` passes. No stack simulation: the web stack holds merges, which can't land by rebase. Not run: Redis, MinIO, a model server, an `https` `API_TARGET` behind the dev proxy. The commits after `5dfc361b` change only docs: this entry and its index row.

## Decisions

- No new ADR. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md): the two Knowledge screens move over together as `serverKnowledge()`, the demo stays on fake data, and `server.ts` writes its shapes by hand. The server's side is [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), proposed.
- **`listCollections` takes a load function's `fetch`,** as `currentUser` does, so the model editor's load uses its own.
- **The proxy has its own agent** and reads and drops the rest of a body already answered. This affects the dev and preview servers only.
- **Reviewed before pushing.** Closed: the proxy stopped sending the target's own name as `Host` (`04bcf65b`), a sentence in web screens still gave the old rule (`282b4611`), and no test held that the load passes its `fetch` (`443417b5`). Recorded below: the blank owner, the size and the two commit findings.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-09-part-7-collections-and-uploads-from-the-server) (part 7), the [web data contract](../../../architecture/web-data-contract.md) (the calls, the polling, `parsed`), [web screens](../../../architecture/web-screens.md) (both Knowledge screens), [the API](../../../architecture/api.md) (connecting the web app), `apps/web/README.md`, [state](../../../state.md) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- An account with no display name, such as one made by `create-user` without `--name`, shows a blank owner and a blank "Added by". A fallback to the email belongs on the server, in a change of its own.
- A read that fails, as during a server restart, ends the watch, and the page shows the error until it is reloaded.
- The model editor's page needs the server's collections to load, and errors if that call fails.
- An upload stays "Scanning…" until part 8, as nothing on the server reads documents yet.
- **Still stand-in:** `indexed` and citations (WP-KN-02 and WP-KN-03), classification (M2), and the access preview's collections, saved models' knowledge, chat attachments, the Documents settings and the ledger screen, which have no endpoint yet.
- The branch's own changes are about 870 lines with this entry, over the planned 430, mostly the proxy's two fixes, the load's own `fetch`, the fake's new rules and the tests; it was not split.
- Two commits are over 100 lines (`fe67f0f8`, 115; `5b3b3270`, 163), and `create-load.test.ts` fails from `98b79e19` until `46d09990`. Neither was rewritten.
- With no pull request, CI (Linux and macOS) has not run this.
