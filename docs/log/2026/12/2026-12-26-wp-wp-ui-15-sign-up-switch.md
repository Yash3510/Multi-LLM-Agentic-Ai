---
title: "apps/web: the sign-up switch"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-UI-15-sign-up-switch
pr: null
work_package: WP-UI-15
author: Yash3510
areas: [apps/web, docs]
tags: [4ce, log, frontend]
---

# apps/web: the sign-up switch

## What changed

- **New Sign Ups is the server's switch in a dev build** ([WP-UI-15, part 4](../../../architecture/frontend.md#wp-ui-15-part-4-the-sign-up-switch)): in Settings, under Admin, Authentication, reading the panel asks `GET /api/admin/settings` and saving it sends `PATCH /api/admin/settings`. The panel's other values, and every other panel, stay stand-in.
- **The panel says so when the server itself keeps sign-up off** (`FOURCE_SIGNUP=off`), which the switch can't change.
- **A settings panel that can't be read or saved shows the message as an error toast,** and a refused save says nothing of success.
- **A demo build keeps the stand-in switch** and shows no note.

## Why

WP-UI-15, part 4: connecting the web app to the accounts server. Until now the switch in the web app changed stand-in data only. [ADR-0048](../../../adr/0048-managing-accounts.md), point 5. The backend stream built it at the owner's direction (2026-12-25), for the frontend owner, Pranay (R3), to review. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/` (`server.ts`, `server.test.ts`, `source.ts`, `source.test.ts`, `index.ts`) | the Authentication panel's switch from the server |
| `apps/web/src/lib/ui/` (`admin-panels.ts`, `components/AdminPanel.svelte`, `components/admin-panel.test.ts`) | the server-off note, refusals as toasts |
| `apps/web/e2e/first-run.spec.ts` | turning sign-up off and on against a real server |
| `apps/web/README.md` | what comes from the server |
| `docs/architecture/` (`frontend`, `web-data-contract`, `design-system`, `api`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

On Windows 11, Node 26.13.1, stacked on `wp/WP-UI-15-access-on-server` at `097c2ebd`.

Tests before the code they test:

- `server.test.ts` and `source.test.ts`: 7 failed.
- `admin-panel.test.ts`: 3 failed, with 2 unhandled rejections.
- The second test in `e2e/first-run.spec.ts` came after the code. With `serverAdminSettings` taken out of `source.ts` it failed; restored.

Break checks, each restored afterwards:

- The check that a save names the switch forced on, and `SERVER_SIGNUP` no longer dropped: 2 tests failed.
- A refused save let through to the success message: 1 test failed.

Then, at `e22a5eb2`, the recipes of `just check`, the web ones as below:

- `lint`: 322 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` pass.
- `test`: 1010 passed, 112 deselected; the deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run. The branch changes no server code.
- `web-e2e`: 117 passed in 2.7 min (54 desktop, 54 tablet, 6 server, 3 first-run). The desktop and tablet tests run the demo build.
- `web-lint` and `web-test`, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1589 files, 0 errors, 0 warnings; Vitest 121 files, 803 tests passed; the web tools' tests 3 files, 21 passed.

The panel with the server-off note was looked at in light and dark. The commits after `e22a5eb2` change only docs: this entry, the log index and `docs/state.md`.

## Decisions

- No new ADR. [ADR-0048](../../../adr/0048-managing-accounts.md), proposed, point 5: the sign-up switch. [ADR-0046](../../../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5: `server.ts` writes its shapes by hand, so this doesn't wait for the generated client (WP-UI-05, part 2).
- **The switch is the panel's existing New Sign Ups,** not a new one elsewhere.
- **A save that doesn't name the switch sends the server nothing,** because saving merges.
- **The server is asked first,** so a refused change keeps nothing.
- **Reviewed before it was pushed.** The review found no bugs and no security gaps, and three places where the docs said too little, all closed: what the settings row of `api.md` connects (`1a29a8ef`), that a save without the switch sends nothing (`698ec73e`), and where each refusal is shown (`e22a5eb2`).

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-ui-15-part-4-the-sign-up-switch) (part 4), the [web data contract](../../../architecture/web-data-contract.md) (the settings calls), the [design system](../../../architecture/design-system.md) (the switch and server errors), [the API](../../../architecture/api.md) (connecting the web app), `apps/web/README.md`, [state](../../../state.md) and the [work log](../../README.md).

## Known limits and follow-ups

No issues are open for these.

- Saving the panel sends the switch as the form holds it, so a change made elsewhere since the panel was read is put back.
- The panel's Default User Role doesn't apply on the server, where a new sign-up always waits for approval.
- Importing an admin config doesn't change the server's switch.
- The panel's words are English in every language.
- A session that ends while the panel is open is left to WP-UI-06, part 5.
- With no pull request, CI (Linux and macOS) has not run this.
