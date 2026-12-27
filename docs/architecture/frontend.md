---
title: Frontend
type: architecture
status: planned
owner: R3
updated: 2026-12-27
covers:
  - apps/web/
tags: [4ce, architecture, frontend]
---

# Frontend

Everything needed to build `apps/web`, the 4CE web UI and Pack Studio, independently of the backend work. **Pranay, the frontend owner, develops it.** The backend stream builds the server and the database on `4ce-core` at the same time. The two meet at one contract: the server's OpenAPI document.

The web UI is not built yet; the backend contract below is. This page is the starting point and the working agreement.

## What is already decided

| Record                                                         | Decides                                                                                                                                                                                                                                        | Status                                                                             |
| -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| [ADR-0035](../adr/0035-frontend-foundations.md)                | Stack and exact versions, static serving from the server, live updates, the fake API until the backend lands, roles and labels, devices, languages, theme, accessibility, no glass, icons, quality gates, clean room                           | proposed; accepted by the frontend owner; R1 to accept §2 (serving) and §5 (roles) |
| [ADR-0036](../adr/0036-mpl-build-tools-and-licence-mapping.md) | How the licence gate treats MPL-2.0 build and test tools (lightningcss, axe-core) and permissive licences Appendix A doesn't name                                                                                                              | proposed; R4 to accept before `apps/web` lands on `4ce-core`                       |
| [ADR-0041](../adr/0041-exact-match-look.md)                    | The look matches the running 4CE app, measured; its amendment sets premium base components (the running app's Phosphor icons, hairline depth, soft focus glow). Supersedes ADR-0035's theme, colour values, no-glass rule and design-lint part | proposed; accepted by the frontend owner; R1 to accept                             |
| [Design system](design-system.md)                              | Tokens, type, spacing, depth, motion, states, numbers, keyboard, tables, print, icons                                                                                                                                                          | planned                                                                            |

Frontend work can proceed against these now. The parts R1 and R4 decide take effect when `apps/web` is merged into `4ce-core`.

A polish pass on `wp/WP-F-10-polish` departs from the exact-match finish on purpose: softer, rounder corners through new radius tokens, full-pill buttons and search fields, and a flat finish with no added depth ([log](../log/2026/11/2026-11-11-wp-wp-f-10-polish.md)).

## Where the code goes

The layout is fixed by the [repository rules](repository.md#layout):

```
apps/web/
├── package.json, package-lock.json   npm, versions pinned exactly (ADR-0035 §1)
├── README.md
├── src/
│   ├── routes/                pages only: load data, compose components
│   └── lib/
│       ├── ui/                the design system: tokens and base components
│       ├── components/<area>/ feature components (chat/, signoff/, studio/ …)
│       ├── stores/            client state
│       ├── api/               typed API client, generated at build, never committed
│       └── i18n/              UI strings per locale
├── static/                    self-hosted fonts, icons, images
└── tests/
```

- **Naming:** Svelte components PascalCase (`SignOffPanel.svelte`), TypeScript modules camelCase (`trustView.ts`), folders kebab-case.
- **No industry words.** The [neutrality check](repository.md#checks) covers `apps/` too: labels such as "Asset" or "Application" come from the active pack's vocabulary, never from the code.
- **No upstream code.** Components the team wrote in the earlier fork are rebuilt from their behaviour on the new tokens, not copied (ADR-0035 §14).

## The backend contract

**Status: built (slice 1).** `GET /api/openapi.json` is the source of truth, and the types are generated from it with openapi-typescript at build time.

**One origin.** The UI and the API are served from the same host; every API path starts with `/api`. In development, the Vite dev server proxies `/api` to the backend, so the browser still sees one origin.

**The contract is [api.md](api.md).** In short: sign in with `POST /api/auth/signin`; the browser keeps an HttpOnly `fource_token` cookie; send the `fource_csrf` cookie's value as `X-CSRF-Token` on every POST, PUT, PATCH or DELETE; errors are `{"error": {"code", "message"}}`.

### User roles and agent roles are different lists

- **User roles** (who a person is): Admin, Author, Reviewer, Viewer, Auditor, Pack Author, Pack Approver. They come back in `roles` and decide what a person may do.
- **Agent roles** (who did a step of a run): Planner, Reader, Analyst, Author, Challenger, Sign-off (ADR-0035 §5). They label the stage rail.

## Running the backend locally

First-run setup, sign-up, sign-in, the session, sign-out, the people list, access roles, the sign-up switch, the base models and collections come from the server in a dev build, so `npm run dev` needs it running:

```
just setup                                     # once: Python, packages, git hooks, a .env with fresh secrets
just dev                                       # the server on http://127.0.0.1:8000, SQLite, no Docker needed
just create-user you@example.com --role Admin  # once: asks for a password
just web-dev                                   # the web app on http://localhost:5173, /api sent to the server
```

`npm run dev` sends `/api` to `http://127.0.0.1:8000`; set `API_TARGET` to use another server. `VITE_4CE_DEMO=1 npm run dev` runs the fully fake app with no server. To test against PostgreSQL instead, run `just services` and set `FOURCE_DATABASE_URL` in `.env` as `.env.example` shows.

### The browser tests' servers

`npm run e2e` starts two throwaway 4CE servers with `e2e/server.ts`, each on a fresh SQLite database with a dev server in front of it. The `server` project runs the sign-in, sign-up, waiting-page, approval, people, ended-session, model-list, collections and signed-out verification tests against the one on port 4312 (dev server 4311), which starts with its accounts. Several of them run at once and find a person by name, so each account in `e2e/account.ts`, and each one a test signs up, needs a name no other has. The `first-run` project runs `e2e/first-run.spec.ts` against the one on port 4315 (dev server 4314), which starts with none, so first-run setup can be tested from the beginning. The sign-up switch is tested there too, after setup, because turning sign-up off on the other server would close it under that project's tests. For that one `server.ts` also writes the setup code, from `fource-server setup-code`, to `test-results/setup-code`, which Playwright empties before each run; the code is never shown (`serve` prints its own line about it on stdout, which Playwright drops). Each server reads its model list from a stand-in model server that `server.ts` serves. Both servers allow one address 600 attempts a minute (`FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`), because every test comes from the same address.

The second server is test set-up only, with no app code, added on `wp/WP-UI-06-first-run-e2e` for Pranay (R3) to review.

## What to build, in order

1. **The screen inventory** (ADR-0035's follow-up): every screen the pitch demo and Phase 1 need, which becomes the frontend's work packages.
2. **WP-F-09:** design tokens, base components and the app shell, with the `/ui` route that shows every component in every state (ADR-0035 §13).
3. **Sign-in, session and sign-out** against slice 1: the first screens with a real backend ([WP-UI-06, part 1](#wp-ui-06-part-1-sign-in-session-and-sign-out-against-the-server)).
4. **Runs in the fake source:** ids, numbered events and following from the last event, so every run screen reads one run ([WP-UI-05, part 1](#wp-ui-05-part-1-runs-in-the-fake-source-followed-from-the-last-event)).
5. **WP-UI-01:** chat, cases and the run view with the stage rail ([part 1, the run view](#wp-ui-01-part-1-the-run-view)). Runs, cases and live events come in later backend slices; until then, the fake source ([web data contract](web-data-contract.md)). Propose each endpoint's shape in a PR to this page, so the backend builds what the screens need.
6. **WP-UI-02** sign-off panel ([part 1, the sign-off page](#wp-ui-02-part-1-the-sign-off-page)), **WP-UI-03** receipt and provenance ([part 1, the full receipt](#wp-ui-03-part-1-the-full-receipt); [part 2, file cards](#wp-ui-03-part-2-deliverables-as-file-cards); [part 3, the audit sheet](#wp-ui-03-part-3-the-audit-sheet)), **WP-UI-04** Sovereignty page.

### WP-UI-06, part 1: sign-in, session and sign-out against the server

**Built** ([log](../log/2026/11/2026-11-17-wp-wp-ui-06-sign-in.md)). The first part of [WP-UI-06](web-screens.md#proposed-work-packages), in the master plan's §12 template. The rest of WP-UI-06 (session expiry with the return path, no-access and error pages) needs WP-ID-02 and WP-UI-05, and is written up when it starts; [part 5](#wp-ui-06-part-5-the-session-ending-with-the-return-path) is the session ending.

**Goal:** a person signs in against a real 4CE server, stays signed in across reloads until the token expires, and signs out. Every other screen stays on its stand-in data.

**Interface:**

- `src/lib/data/server.ts`: `serverSession()`, the `DataSource` calls `currentUser`, `signIn`, `signOut`, `setupStatus`, `signUp` and `createFirstAccount` over `fetch`, and `ServerError` (`code`, `status`, `message`).
- `chooseSource` (`src/lib/data/source.ts`): a demo build (`VITE_4CE_DEMO=1`) stays fake throughout; a dev build takes those calls from the server and everything else from the fake replay; a production build is still refused.
- `npm run dev` proxies `/api` to `API_TARGET`, by default `http://127.0.0.1:8000` (`just dev`).

**Inputs and outputs:**

- `signIn(email, password)` sends `POST /api/auth/signin` and answers the person: `name` is `display_name` (the email when that is empty), and `role` is `admin` for the Admin role, `user` otherwise ([part 2](#wp-ui-06-part-2-the-waiting-page) adds `pending`).
- `currentUser()` sends `GET /api/auth/session`: the person on 200, `undefined` on 401 or when no 4CE answer comes back.
- `signOut()` sends `POST /api/auth/signout` with `X-CSRF-Token` set to the `fource_csrf` cookie's current value. 204 and 401 both mean signed out.
- An error answer, `{"error": {"code", "message"}}`, becomes a `ServerError` that carries the server's message. Anything else (no answer, or a status without that envelope, such as the dev proxy's 500 while the server is down) becomes `unreachable`: "Can't reach the 4CE server. Check that it's running, then try again."
- `setupStatus()` answers `{ firstAccount: false }`; `signUp` and `createFirstAccount` refuse, because accounts are made with `fource-server create-user` ([part 3](#wp-ui-06-part-3-first-run-setup-on-the-server) connects first-run setup, [part 4](#wp-ui-06-part-4-sign-up-on-the-server) sign-up).
- When sign-out fails, the shell shows the message as an error toast and stays where it is.

**Acceptance tests:**

- Vitest, with `fetch` stubbed (`server.test.ts`, `source.test.ts`):
  1. sign-in posts the email and password as JSON and maps the answer; the password is in no answer, storage or URL;
  2. for `invalid_credentials` (401), `account_locked` (423), `rate_limited` (429) and `rate_limit_unavailable` (503) the error is the server's message, with its code and status;
  3. a rejected `fetch` and a 500 without the envelope are `unreachable`;
  4. the session is the person on 200, and `undefined` on 401 or `unreachable`; it asks with a load function's own `fetch` when given one;
  5. sign-out sends the CSRF cookie's value; 204 and 401 resolve; `csrf_failed` and `unreachable` reject;
  6. `chooseSource`: demo is fake throughout, dev signs in through the server and keeps the fake rest, production is refused.
- Playwright (`e2e/sign-in.spec.ts`), through the dev server against `fource-server`, started with `uv run fource-server migrate` and `serve` on a throwaway SQLite database. A `beforeAll` hook loads the app once first: the dev server compiles it on the first page it serves, which takes the Windows CI runner longer than an assertion's 5 s.
  7. a wrong password shows the server's message, keeps the email and clears the password;
  8. the right password opens the app, a reload stays signed in, and signing out returns to sign-in, where a reload stays;
  9. five wrong passwords lock the account, and the sixth attempt says when to try again.

**Ledger:** nothing new; the server already records every sign-in, failure, lockout and sign-out.

**Files:** `src/lib/data/` (`server.ts`, `source.ts` and their tests), `src/lib/ui/components/AppShell.svelte`, `vite.config.ts`, `playwright.config.ts`, `e2e/` and the README, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), an ADR for connecting screens one at a time, `state.md` and a work-log entry.

**Neutrality:** no sector terms.

**Out of scope:** the generated client (WP-UI-05); the rest of WP-UI-06; roles other than Admin (WP-ID-02); sign-up and the first account, which the server doesn't offer; the server serving the built UI.

**Depends on:** WP-ID-01 and the sign-in rate limit (WP-F-07), both built. No new dependency.

**Reviewer:** R3.

**Size:** one pull request.

### WP-UI-05, part 1: runs in the fake source, followed from the last event

**Built, in draft PR 6** ([log](../log/2026/11/2026-11-25-wp-wp-ui-05-run-contract.md)). The first part of [WP-UI-05](web-screens.md#proposed-work-packages), in the master plan's §12 template. The generated client and the live-event transport wait for the server's run endpoints (WP-RT-01). Until then the fake source is the stand-in, with no MSW ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md)).

**Goal:** a run has an id and numbered events. A screen can read it as it stands and follow it from the last event it saw, so the chat, the run view, the sign-off page, the receipt and the audit sheet all show the same run (ADR-0035 §3).

**Interface:**

- `src/lib/data/types.ts`: `Run` (id, chat, question, events, finished) and `RunEvent`, a `StreamEvent` with its `seq`, counted from 1 in each run. A response `Message` carries its `runId`.
- `DataSource`: `ask(chatId, question)` starts a run and returns its id; `getRun(id)`; `followRun(id, after, signal?)`; `cancelRun(id)`; `decide(runId, outcome)`.
- `src/lib/data/runs.ts`: `watchRun(source, id, after, signal?)` follows a run to its end and, when the connection drops, follows again after the last event it saw.
- Proposed endpoints for WP-RT-01: in [Routes the next screens need](#routes-the-next-screens-need), which replaced the first sketch here on 2026-12-27.

**Inputs and outputs:**

- `followRun` yields the events after `after`, then each new one as it happens, and ends when the run ends (`done`, `stopped` or `error`) or the signal aborts. It stays open while the run waits for sign-off. It rejects for a run that doesn't exist, and a negative `after` starts at the first event.
- A follow can end before the run does: the connection dropped. Following again after the last `seq` seen gives the rest, with no gap and no repeat.
- `cancelRun` ends a live run with `stopped`. Aborting a follow only stops listening; the run carries on.
- `decide` records the decision as the signed-in person's, so a screen never names who decided. Followers then get `decision`, `receipt` and `done`.
- The fake's scripted runs play at real pace: the full chain to sign-off; a Challenger FAIL and a replan (a question about rounding); an error at the Analyst (a question about the server being down); a connection that drops once at the Analyst (a question about the connection dropping). The stored chats' runs are `run-demo` and `run-0142`.
- The chat (`/c/[id]`) follows its run: Stop cancels it, leaving the chat stops following, and a dropped connection resumes after a second.

**Acceptance tests:**

- Vitest (`fake.test.ts`, `runs.test.ts`):
  1. a run streams through the chain in time order to sign-off, its events numbered 1, 2, 3 and on, with no gap;
  2. after `decide`, a follower gets `decision`, `receipt` and `done` with the signed-in person's name, and `getRun` shows the run finished;
  3. following after `seq` n gives exactly the events after n;
  4. `cancelRun` ends a live run with `stopped`, and nothing comes after it;
  5. aborting a follow stops it, and the run carries on to sign-off;
  6. the dropping run's first follow ends early, and `watchRun` carries on after the last event, with no gap and no repeat, to the end;
  7. the stored chats' runs are found by id, finished, with their messages' events.
- Playwright (`e2e/chat.spec.ts`, on the demo build): a question whose connection drops still reaches sign-off, and typing `approve` releases it with a receipt.

**Ledger:** nothing new; the fake writes no ledger entries.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `runs.ts` and their tests), `src/routes/c/[id]/+page.svelte` and `e2e/chat.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), an amendment to ADR-0046, `state.md` and a work-log entry.

**Neutrality:** no sector terms.

**Out of scope:** the generated client and the WebSocket (the rest of WP-UI-05, after WP-RT-01); the run view and every other new screen (WP-UI-01 onwards); MSW; any new dependency.

**Depends on:** nothing built yet on the server; WP-RT-01 for the server side.

**Reviewer:** R3.

**Size:** one pull request.

### WP-UI-01, part 1: the run view

**Built, in draft PR 8** ([log](../log/2026/11/2026-11-26-wp-wp-ui-01-run-view.md)), stacked on WP-UI-05, part 1. The run view part of [WP-UI-01](web-screens.md#proposed-work-packages), in the master plan's §12 template; cases are part 2. It runs on the fake source until the server serves runs (WP-RT-01).

**Goal:** one run in full at `/runs/[runId]`: where it is, what each stage did, what was checked, and its receipt once released. It reads the same run the chat follows, by id, and follows it from the last event it has, through a dropped connection (ADR-0035 §3).

**Interface:**

- `src/routes/runs/[runId]/`: `+page.ts` loads the run with `getRun`; an unknown id is a 404.
- `stageDetails(events)` in `src/lib/data/stages.ts`: what each rail stage did. That is its status lines, with the time since the run started and the try they belong to; the tool calls and sources found while it worked (the Reader's inside the Analyst's, as on the rail); and the text it drafted.
- `watchRun(source, id, after, { signal, retryMs, onreconnecting })`: the signal and the retry wait move into an options object, which also tells the screen when a dropped connection starts and stops reconnecting.
- `StageRail`: given `onselect`, its nodes become tabs that open a stage's detail, for any reached node, live or finished. ←/→, Home and End move between them, and Enter opens one. `onshown` reports where the rail's light rests. Without these (the chat) nothing changes.
- `StatusLine`: `reconnecting` reads "Connection lost. Reconnecting…" on a live run; `href` adds a link to the run view.
- `ReceiptStrip` shows its Audit button only when given `onaudit`: the run view's audit sheet comes with WP-UI-03.
- `AnswerBody`: the answer's prose and its styles, moved out of `ResponseMessage` unchanged, so the run view shows the Author's draft as the chat shows an answer.
- The fake keeps a question asked in a chat with it, and `getChat` gives each answer as far as its run has got. The chat opened again follows a live answer after its last event, so leaving it for the run view loses nothing (planned for WP-UI-02, brought forward because the run view's link needs it).
- No new endpoint. The run view reads `GET /api/runs/{run_id}` and the run's events, and cancels with `POST /api/runs/{run_id}/cancel`, as proposed in [WP-UI-05, part 1](#wp-ui-05-part-1-runs-in-the-fake-source-followed-from-the-last-event).

**Inputs and outputs:**

- A live run shows the rail with the working node, the status line, a Cancel button and the selected stage's detail. The detail follows the rail's light, which trails a live run one hop at a time, until the person picks a stage. A finished run shows the rail as it ended; a released one adds the receipt, what was checked and the details panel, as in the chat.
- A stage's detail shows its lines, with a second try marked as one; the Analyst's tool calls and sources (the Reader's included); the Author's draft; the Challenger's lines and the checks with their verdicts; and at Sign-off, who decided and when, or that it is waiting. A node not reached opens nothing.
- Cancel ends the run `stopped`, in the run view and in the chat.
- A dropped connection: the status line says "Connection lost. Reconnecting…" until the follow resumes, in the run view and in the chat. No event is missed or repeated.
- Each answer in the chat that has a run links to its run view, and the chat opened again shows the question asked there and follows its answer on.
- A run that stopped with an error shows the run error card, without a retry: retrying belongs to the chat.

**Acceptance tests:**

- Vitest:
  1. `stageDetails`: the normal run gives the Planner its line, the Analyst the Reader's search with its tool call and both sources, the Author the answer's text and the Challenger its two lines. The replanned run marks the second try's Analyst, Author and Challenger lines as try 2, and gives the Challenger the replan line;
  2. `watchRun` calls `onreconnecting(true)` when a follow ends early and `onreconnecting(false)` when it follows again, once each for the dropping run, and never for a run whose connection holds;
  3. `StageRail` with `onselect` draws tabs, the selected one `aria-selected`; a click selects; ←/→ move across the reached nodes and Enter selects; a node not reached is disabled; `onshown` reports where the light rests, trailing a live run;
  4. `StatusLine` with `reconnecting` replaces the live line and announces it; with `runId` it links to the run view;
  5. the fake keeps a question asked in a chat with it, its answer as far as the run has got, and another source keeps its own chats;
  6. `ReceiptStrip` without `onaudit` has no Audit button.
- Playwright (`e2e/run-view.spec.ts`, on the demo build):
  7. the stored run `run-0142` shows the rail released and the receipt; the Analyst's tab shows the search and the sources; → then Enter opens the Author's draft;
  8. a question asked in the chat links to its run view, which follows the run live; Cancel stops it, and the chat opened again shows it stopped;
  9. an unknown run id is not found.

**Ledger:** nothing new; the fake writes no ledger entries.

**Files:** `src/routes/runs/[runId]/`, `src/lib/data/` (`stages.ts`, `runs.ts`, `fake.ts` and their tests), `src/lib/ui/components/` (`StageRail.svelte`, `StatusLine.svelte`, `AnswerBody.svelte`, `ResponseMessage.svelte`, `ReceiptStrip.svelte` and their tests), `src/routes/c/[id]/+page.svelte` and `e2e/run-view.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Neutrality:** no sector terms; fixture values stay neutral.

**Out of scope:**

- the sign-off page and Return with a reason (WP-UI-02);
- the full receipt, file cards, the audit sheet and the classification banner (WP-UI-03);
- the assessment and evidence review (WP-UI-08, WP-UI-07);
- cases (part 2);
- the routing table, budgets spent and "could not check", which the run record doesn't carry yet;
- the shell's connection banner, which waits for the one shared connection (the rest of WP-UI-05).

**Depends on:** WP-UI-05, part 1 (draft PR 6).

**Reviewer:** R3.

**Size:** one pull request.

### WP-UI-02, part 1: the sign-off page

**Built, in draft PR 9** ([log](../log/2026/11/2026-11-26-wp-wp-ui-02-sign-off-page.md)), stacked on WP-UI-01, part 1. The first part of [WP-UI-02](web-screens.md#proposed-work-packages), in the master plan's §12 template; Return with a reason is part 2. The frontend owner decided on 2026-11-25 that sign-off stays in the chat and gets this page too, both reading one run.

**Goal:** a named person decides at `/runs/[runId]/sign-off` whether a run's work is released. The page is the run view with the sign-off panel docked, on the same run as the chat, so a decision taken in either shows in both.

**Interface:**

- `/runs/[runId]/sign-off` is its own route, whose page renders the run view's page with `signOff` set, so both addresses are one page on one run and only the second docks the panel. (An optional route segment would do the same in one folder, but the repository's folder rule allows plain `[param]` folders only.)
- The panel is the chat's `SignOffPanel`, open only while the run waits at the gate. `decide(runId, outcome)` records the decision. If the source refuses it, because someone decided first, the page says nothing was released.
- While the run waits, the run view's Sign-off stage links to this page.
- No new endpoint: the decision is `POST /api/runs/{run_id}/decision`, as proposed in [WP-UI-05, part 1](#wp-ui-05-part-1-runs-in-the-fake-source-followed-from-the-last-event).

**Inputs and outputs:**

- At the gate the panel shows the draft, the checks, the sources and the typed-word release, as in the chat. `approve` releases and Withhold withholds; the run then goes on to its decision, receipt and end on the page, and the chat shows the same.
- Before the gate the page is the live run view, with a line saying the panel opens at the gate. After the decision it is the decided run view with its receipt.
- A decision the source refuses: "Nothing was released:" and the reason, and the run view stays as the source has it.

**Acceptance tests:**

- Vitest: nothing new; the page is made of components that already have tests.
- Playwright (`e2e/sign-off.spec.ts`, on the demo build): a question asked in the chat, opened at its sign-off page, waits for the gate, then `approve` releases it there and the chat shows it released; a decided run's sign-off page has no panel.

**Ledger:** nothing new; the fake writes no ledger entries.

**Files:** `src/routes/runs/[runId]/` (the run view, with the docked panel), `src/routes/runs/[runId]/sign-off/` and `e2e/sign-off.spec.ts`, all under `apps/web/`.

**Docs:** this page, [web screens](web-screens.md), `state.md` and a work-log entry.

**Neutrality:** no sector terms.

**Out of scope:** Return with a reason (part 2); the receipt in full and the audit sheet (WP-UI-03); the maker-checker, two-person and authority states (WP-UI-10); the classification and risk tier in the panel, which the run record doesn't carry yet.

**Depends on:** WP-UI-01, part 1 (draft PR 8).

**Reviewer:** R3.

**Size:** one pull request, under ~400 changed lines.

### WP-UI-02, part 2: Return with a reason

**Built, in draft PR 10** ([log](../log/2026/11/2026-11-26-wp-wp-ui-02-return-with-reason.md)), stacked on part 1. web-screens.md gives the sign-off panel a Return that sends the work back with a reason; the frontend owner asked for it in the chat's panel too (2026-11-25).

**Goal:** the person at the gate can return the work with a reason instead of releasing it, from the sign-off page or the chat, and the reason stays with the run.

**Interface:**

- `decide(runId, outcome, reason?)`: a reason goes with `withheld` and makes it a return; a blank reason is refused. The `decision` event carries the `reason`.
- `SignOffPanel`: Return opens a reason field in place of the typed word, with Cancel; Return it is enabled only once a reason is written. Withhold stays, for keeping the work back without a reason.
- The rail's Sign-off node notes `returned`, with the withheld dash, which is the design system's returned glyph. The run view's Sign-off stage says who returned it, when and why, and the chat shows the reason under the answer.
- No new endpoint: the reason goes in `POST /api/runs/{run_id}/decision` with the outcome.

**Inputs and outputs:**

- Return, a reason, Return it: the run is decided withheld with that reason, nothing is released, and it ends without a receipt, as a withheld run does.
- Cancel, or Escape in the reason field, goes back to the typed word with nothing decided.

**Acceptance tests:**

- Vitest:
  1. the fake records the reason with a return and refuses a blank one;
  2. `deriveRun` notes `returned` for a withheld decision with a reason, and `withheld` without one;
  3. the panel's Return asks for a reason, sends it with `withheld`, stays disabled while the reason is blank, and Cancel goes back.
- Playwright (`e2e/return.spec.ts`, on the demo build): a run returned from the chat's panel shows the reason under the answer and in its run view's Sign-off stage.

**Ledger:** nothing new; the fake writes no ledger entries. The server records the decision with its reason (WP-LG-01, `approval.decision`).

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `stages.ts` and their tests), `src/lib/ui/components/` (`SignOffPanel.svelte`, `ResponseMessage.svelte`, `signoff.test.ts`), `src/routes/c/[id]/+page.svelte`, `src/routes/runs/[runId]/+page.svelte` and `e2e/return.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Neutrality:** no sector terms.

**Out of scope:** a returned run going back to the agents for another try; for now a return ends the run, and asking again is a new question. Also out of scope: the receipt in full and the audit sheet (WP-UI-03).

**Depends on:** WP-UI-02, part 1 (draft PR 9).

**Reviewer:** R3.

**Size:** one pull request, under ~400 changed lines.

### WP-UI-03, part 1: the full receipt

**Built, in draft PR 11** ([log](../log/2026/11/2026-11-26-wp-wp-ui-03-receipt.md)), stacked on WP-UI-02, part 2. The first part of [WP-UI-03](web-screens.md#proposed-work-packages); deliverables as file cards are part 2, and the audit sheet part 3.

**Goal:** a released run's receipt gives the whole sealed record, where people already look: the details panel under the answer in the chat and at the end of the run view.

**Interface:**

- `Receipt` gains the record's other facts: the `classification` in the pack's words, the `pack` (name, version and hash), the `routing` table (each role's model), the `skills` used with their version hashes, and the `ledger` position.
- `DetailsPanel` gains a Receipt tab, last, given the `receipt` and the `decision`. It shows the fingerprint short with Show all and Copy, who decided and when with the time zone, the classification, pack, models, skills ("None used" when none), external connections, ledger entry and working time. A run with no receipt has no tab, and the record never changes after release.
- The working time is the run's own: the fake sets `seconds` from the run's stages, so the receipt and the status line agree. The fake's record is neutral: classification Internal, the pack the run was asked under (Core 1.0.0 for the stored runs), no skills, ledger entry 1042.
- No new endpoint: these come with the run's `receipt` event.

**Acceptance tests:**

- Vitest: the fake's receipt carries the record and the run's working time; the Receipt tab shows the short fingerprint, the whole one on Show all, who decided, the pack, the models and the ledger entry.
- Playwright (`e2e/run-view.spec.ts`): the stored run's Receipt tab, in the run view and the chat, gives the pack, the ledger entry and the whole fingerprint.

**Ledger:** nothing new; the fake writes no ledger entries.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts` and its test), `src/lib/ui/components/` (`DetailsPanel.svelte`, `ReceiptStrip.svelte`, `ResponseMessage.svelte`, `signoff.test.ts`), `src/routes/runs/[runId]/+page.svelte` and `e2e/run-view.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Neutrality:** no sector terms; the pack and classification are neutral stand-ins.

**Out of scope:** deliverables as file cards (part 2); the audit sheet (part 3); the QR code and evidence-pack export (M2); the compact sovereignty view beyond the egress count (WP-UI-04).

**Depends on:** WP-UI-02, part 2 (draft PR 10).

**Reviewer:** R3.

**Size:** one pull request, under ~400 changed lines.

### WP-UI-03, part 2: deliverables as file cards

**Built, in draft PR 12** ([log](../log/2026/11/2026-11-27-wp-wp-ui-03-file-cards.md)), stacked on part 1. The file card web-screens.md defines, used first for a released run's deliverables.

**Goal:** the documents a released run produced show as file cards under its receipt, in the chat and at the end of the run view.

**Interface:**

- `FileInfo` in `types.ts`: a file's name, kind (`docx`, `xlsx`, `pptx`…), size in bytes, SHA-256, classification and state (`uploading`, `scanning`, `parsing`, `ready`, `failed`). `Receipt.deliverables` lists the run's files.
- `FileCard`: the kind's Phosphor file icon and a neutral type tag, the name, the size (as the knowledge pages write it), the hash prefix and the classification; a file not yet ready says its state. `ReceiptStrip` shows the deliverables' cards, so both pages get them.
- No new endpoint: the files come with the run's `receipt` event. Opening or downloading one waits for files from the server.

**Acceptance tests:**

- Vitest: the fake's receipt lists a ready `docx`; `FileCard` shows the tag, name, size, hash prefix and classification, and the state of a file not yet ready.
- Playwright (`e2e/run-view.spec.ts`): the stored run's deliverable card shows in the run view and the chat.

**Ledger:** nothing new. **Neutrality:** no sector terms; the file name uses the fixtures' neutral case id.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/` (`FileCard.svelte` and its test, `ReceiptStrip.svelte`) and `e2e/run-view.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** opening and downloading files, upload progress, and attachments in the composer (WP-UI-09); revision cards per deliverable version; the audit sheet (part 3).

**Depends on:** WP-UI-03, part 1 (draft PR 11). **Reviewer:** R3. **Size:** one pull request, under ~400 changed lines.

### WP-UI-03, part 3: the audit sheet

**Built, in draft PR 13** ([log](../log/2026/11/2026-11-27-wp-wp-ui-03-audit-sheet.md)), stacked on part 2. The audit sheet web-screens.md defines at `/runs/[runId]/audit`, following the design system's print rules.

**Goal:** a decided run as a printed A4 record, from the run view's Audit button, so paper and screen agree.

**Interface:**

- `src/routes/runs/[runId]/audit/`: `+page.ts` loads the run (an unknown id is a 404); `+page.svelte` is the sheet. On screen it is a print preview with one Print button; in print only the sheet shows, black on white with 1 px rules.
- The sheet: the header (the 4CE mark, the classification banner and "Audit sheet"), the question, the static rail, the approval block (who, when with the time zone, the fingerprint in groups of four), the review shown (the released text and each check's verdict with the sources it cites), the record (pack with its hash in groups of four, models, external connections, ledger entry) and the footer (printed when and by whom, and the ledger entry). A run not yet decided says so and links to its run view.
- Hashes print whole in groups of four with the format module's `formatHashFull` (and short with `formatHashShort`). The Receipt tab now uses them too, and gives the pack hash Show all and Copy like the fingerprint.
- The run view's receipt gets its Audit button back, opening the sheet; the chat's still opens its audit record.

**Acceptance tests:**

- Vitest: the Receipt tab shows the fingerprint and the pack hash whole, in groups of four, on their Show all buttons.
- Playwright (`e2e/audit.spec.ts`): the stored run's audit sheet, opened from its run view, has the banner, the approver, the grouped fingerprint and the checks, and one Print button; a run not yet decided says so.

**Ledger:** nothing new; printing writes no entry yet. **Neutrality:** no sector terms.

**Files:** `src/routes/runs/[runId]/audit/`, `src/routes/runs/[runId]/+page.svelte`, `src/lib/ui/components/DetailsPanel.svelte` and `signoff.test.ts`, and `e2e/audit.spec.ts` and `e2e/run-view.spec.ts`, all under `apps/web/`.

**Docs:** this page, [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the QR code in the footer (M2, after the QR step is approved); the organisation's own mark (the 4CE mark stands in); the chat's audit record dialog, which stays as it is.

**Depends on:** WP-UI-03, part 2 (draft PR 12). **Reviewer:** R3. **Size:** one pull request, under ~400 changed lines.

### WP-UI-07, part 1: evidence review

**Built, in draft PR 14** ([log](../log/2026/11/2026-11-27-wp-wp-ui-07-evidence-review.md)), stacked on WP-UI-03, part 3. The first part of [WP-UI-07](web-screens.md#proposed-work-packages). Step 3 of the plan goes in six pull requests: evidence review in four parts (part 2: pages, zoom and pan; part 3: Verify; part 4: Correct), then the assessment in two (WP-UI-08).

**Goal:** check what the Reader read from a piece of evidence against the page itself, at `/evidence/[evidenceId]`.

**Interface:**

- `Evidence` and `Observation` in `types.ts`: an evidence item's name, the `<Document kind>` it was read as, its pages (image and size), the reader's model, and its observations. Each observation has a number in reading order, its page, a box as fractions of the page, a label, a value and unit, and a confidence. `getEvidence(id)` gives one, and a `Source` can name the `evidenceId` it was read from.
- The evidence viewer: the page image with numbered boxes, and the observation list in step with them. Selecting a box selects its row and the reverse. An observation read with less than full confidence shows the dashed `observation-unsure` glyph and "check". `?box=` opens with that box selected.
- The run view's Analyst stage links each source that has evidence to its review.
- Proposed endpoint for the backend: `GET /api/evidence/{evidence_id}`.

**Acceptance tests:**

- Vitest: the fake gives the stored run's evidence with its observations; the viewer keeps box and row selection in step, and marks an unsure observation.
- Playwright (`e2e/evidence.spec.ts`): from the stored run's Analyst stage to the evidence review; `?box=` opens with its box selected.

**Ledger:** nothing new. **Neutrality:** no sector terms; the page and its values use the fixtures' neutral case, rule and units.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/EvidenceViewer.svelte` and its test, `src/routes/evidence/[evidenceId]/`, `src/routes/runs/[runId]/+page.svelte` and `e2e/evidence.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** zoom and pan, page navigation (part 2); Verify and Correct (parts 3 and 4); the Reader's live reading; capture on tablets.

**Depends on:** WP-UI-03, part 3 (draft PR 13). **Reviewer:** R3. **Size:** one pull request, 533 changed lines, accepted in review.

### WP-UI-07, part 2: pages, zoom and pan

**Built, in draft PR 15** ([log](../log/2026/11/2026-11-27-wp-wp-ui-07-pages-and-zoom.md)), stacked on WP-UI-07, part 1. The rest of evidence review goes in three pull requests, each planned under about 400 changed lines: this one, then Verify (part 3), then Correct (part 4).

**Goal:** move between a piece of evidence's pages and read one closely, at `/evidence/[evidenceId]`.

**Interface:**

- Page navigation: Previous page and Next page around "Page n of m", when the evidence has more than one page. The list shows that page's observations, so boxes and rows stay in step.
- `?page=` opens a page. `?box=` opens its box's page, with the box selected.
- Zoom, from 100 % (the page fits) to 400 %, with Zoom out and Zoom in by pointer or keyboard. The point at the centre stays there.
- Pan when zoomed: the page scrolls in its frame, by wheel, trackpad, touch or scrollbar, and by keyboard with the arrow keys once the page or a box has focus. The page is a region named for its page and zoom ("Page 2 of 2, zoom 200%"). With nothing focusable in it, current Chrome and Firefox let it take focus, so a page with nothing read still pans there; Safari doesn't.
- The fake's stored run reads a second page.

**Acceptance tests:**

- Vitest: the fake's evidence has two pages; the viewer moves between pages with the list following, opens on the page asked for or the page of `?box=`, zooms from 100 % to 400 % and back, and names the page as a region for its page and zoom.
- Playwright (`e2e/evidence.spec.ts`): `?page=2` opens the second page and `?box=4` the page its box is on; zoomed in by keyboard, the arrow keys pan the page.

**Ledger:** nothing new. **Neutrality:** no sector terms; the second page uses the fixtures' neutral case and units.

**Files:** `src/lib/data/fake.ts` and `fake.test.ts`, `src/lib/ui/components/EvidenceViewer.svelte` and its test, `src/routes/evidence/[evidenceId]/` and `e2e/evidence.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** Verify and Correct (parts 3 and 4); zoom by wheel or pinch beyond the browser's own; dragging the page to pan with a mouse; keeping the address in step with the page shown.

**Depends on:** WP-UI-07, part 1 (draft PR 14). **Reviewer:** R3. **Size:** one pull request, planned at about 340 changed lines.

### WP-UI-07, part 3: Verify

**Built, in draft PR 16** ([log](../log/2026/11/2026-11-27-wp-wp-ui-07-verify.md)), stacked on WP-UI-07, part 2. Planned under about 400 changed lines; Correct follows in part 4.

**Goal:** accept an observation as read, and see who verified each one and when, at `/evidence/[evidenceId]`.

**Interface:**

- `Observation.verified` in `types.ts`: who verified it and when. `verifyObservation(evidenceId, observationId)` records the signed-in person and the time and gives the observation back. Verifying again keeps the first record; an unknown evidence or observation is refused.
- The fake keeps its evidence per source, so a verification lasts until the page reloads. The stored run's first observation arrives verified.
- Evidence review: each row not yet verified has Verify, and a verified row says "Verified by" the person and the date and time, with the `check` glyph. A verified observation is settled: "check" goes and its box is drawn solid, while its confidence stays. After a verify the page loads the evidence again; a refusal shows as an error toast.
- Proposed endpoint for the backend: `POST /api/evidence/{evidence_id}/observations/{observation_id}/verify`, giving the observation and writing the `observation.verified` ledger entry (WP-LG-01).

**Acceptance tests:**

- Vitest: the fake records who verified and when, keeps the first record, and refuses an unknown observation; the viewer offers Verify only on an observation not yet verified and only when given a way to verify, and says who verified one and when.
- Playwright (`e2e/evidence.spec.ts`): Verify on the stored run's evidence says who verified it, still shown after moving to another page and back.

**Ledger:** the backend writes `observation.verified`; the fake writes nothing. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/EvidenceViewer.svelte` and its test, `src/routes/evidence/[evidenceId]/+page.svelte` and `e2e/evidence.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** Correct (part 4); sealing an observation a released assessment used (with the assessment, WP-UI-08); who may verify (the Author and the Reviewer), which the server decides.

**Depends on:** WP-UI-07, part 2 (draft PR 15). **Reviewer:** R3. **Size:** one pull request, planned at about 280 changed lines.

### WP-UI-07, part 4: Correct

**Built** on `wp/WP-UI-07-correct`, with no pull request ([log](../log/2026/11/2026-11-30-wp-wp-ui-07-correct.md)), stacked on WP-UI-07, part 3. Planned under about 400 changed lines; the last of evidence review's four parts.

**Goal:** enter the right value and unit for an observation read wrongly, keeping what was read, at `/evidence/[evidenceId]`.

**Interface:**

- In `types.ts`: an observation's `units`, the units of its parameter's dimension (none for a value without a unit), and `read`, what the Reader read, kept once someone corrects it; its `value` and `unit` are then the corrected ones, which rules use. `correctObservation(evidenceId, observationId, value, unit)` records the signed-in person and the time in `verified`, like Verify.
- A refused correction throws a `FieldError` naming its field (`value` or `unit`): an empty value, a value that isn't a number where the parameter has units, or a unit outside the parameter's dimension. Correcting an observation already verified is refused.
- Evidence review: beside Verify, Correct opens a form under the row, filled with what was read: the value, and the unit from the parameter's units. A refusal shows on its field. A corrected row shows the corrected value and says who corrected it and when, and what was read.
- Proposed endpoint for the backend: `POST /api/evidence/{evidence_id}/observations/{observation_id}/correct` with `{value, unit}`, giving the observation, or 422 with the field and the reason; it writes the `observation.verified` ledger entry (WP-LG-01).

**Acceptance tests:**

- Vitest: the fake keeps what was read and records the correction and who made it; it refuses an empty value, a non-number for a quantity, a unit outside the dimension and an observation already verified. The viewer's Correct opens with what was read, sends what was entered, shows a refusal on its field, and shows a corrected observation with what was read.
- Playwright (`e2e/evidence.spec.ts`): correcting the stored run's Duration shows the new value, who corrected it, and what was read.

**Ledger:** the backend writes `observation.verified`; the fake writes nothing. **Neutrality:** no sector terms; units are the fixtures' neutral ones.

**Files:** `src/lib/data/` (`types.ts`, `errors.ts`, `index.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/EvidenceViewer.svelte` and its test, `src/routes/evidence/[evidenceId]/+page.svelte` and `e2e/evidence.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** converting between units (a correction keeps the unit entered); sealing (with the assessment, WP-UI-08); who may correct, which the server decides.

**Depends on:** WP-UI-07, part 3 (draft PR 16). **Reviewer:** R3. **Size:** one pull request, planned at about 380 changed lines.

### WP-UI-08, part 1: the assessment's verdicts

**Built** on `wp/WP-UI-08-assessment-verdicts`, with no pull request ([log](../log/2026/11/2026-11-30-wp-wp-ui-08-assessment-verdicts.md)), stacked on WP-UI-07, part 4; the owner asked for no pull requests for now (2026-11-30). The first part of [WP-UI-08](web-screens.md#proposed-work-packages); calculations and the authority result follow in part 2.

**Goal:** show how the rules decided a run, verdict by verdict, at `/runs/[runId]/assessment`. The model never issues a verdict (§4.6); this page shows the Rule Engine's.

**Interface:**

- `Assessment` and `RuleVerdict` in `types.ts`: the pack the rules came from (name, version, hash), and per rule its id, type, parameter, the value it used with its unit and the observation it came from, the limits as written, the verdict, the clause and the disposition, and the rule's definition as lines for expanding the row. `getAssessment(runId)` gives a run's assessment, or none when no rules applied (an `ask` or `chat` run).
- `/runs/[runId]/assessment`: the verdicts as a compact table with the verdict's `StatusMark`; a value links to its evidence box (`/evidence/[evidenceId]?box=`); a row expands inline to show the rule's bands or expression. A run with no rules applied says so, with its task type.
- The run view's Analyst stage links to the assessment.
- The fake's stored run has an assessment over its evidence, in the fixtures' neutral pack.
- Proposed endpoint for the backend: `GET /api/runs/{run_id}/assessment`.

**Acceptance tests:**

- Vitest: the fake gives the stored run's assessment and none for a run without rules; the page shows each verdict with its value, limits, clause and pack, expands a row to its rule, and says when no rules applied.
- Playwright (`e2e/assessment.spec.ts`): from the stored run's Analyst stage to its assessment, and from a verdict's value to its evidence box.

**Ledger:** nothing new. **Neutrality:** no sector terms; the fixtures' neutral pack, rules and units.

**Out of scope:** calculations and the authority result (part 2); verdicts arriving live; sealing after release; a value refused for a wrong dimension.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/runs/[runId]/assessment/` (`+page.ts`, `+page.svelte` and its test), `src/routes/runs/[runId]/+page.svelte` and `e2e/assessment.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Depends on:** WP-UI-07, part 4 (`wp/WP-UI-07-correct`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### Fix: ids in in-app links

**Built** on `fix/WP-UI-07-id-links`, with no pull request ([log](../log/2026/11/2026-11-30-fix-wp-ui-07-id-links.md)), stacked on WP-UI-08, part 1. Found in the review of draft PR 14; the owner approved the fix (2026-11-30).

**Problem:** `Link` put its path through SvelteKit's `resolve()`, which reads a path as a route id. An id shaped like a route group, `(draft)`, was dropped, so the link went to the wrong page, and one holding `[y]` threw while the page rendered. No link encoded its id, so a `?`, `#` or `%` in one broke it too.

**Fix:** `appHref` puts only the base path in front of a path (what `resolve('/')` gives), and every link built from an id encodes it with `encodeURIComponent`: the run view's four and its Audit button, the audit sheet's two, the assessment's two, the status line's and the sidebar's.

**Tests:** `app-href.test.ts` keeps `(draft)` and `x[y]z`; `status-line.test.ts` and `assessment.test.ts` encode odd ids in their links. Each failed before the fix.

**Not changed:** the replica's links built with `resolve('/x/[id]', …)` keep `(x)` and `[x]` but don't encode `?`, `#` or `%`.

### WP-UI-08, part 2: calculations and the authority result

**Built** on `wp/WP-UI-08-assessment-calculations`, with no pull request ([log](../log/2026/11/2026-11-30-wp-wp-ui-08-assessment-calculations.md)), stacked on the fix for ids in links (after WP-UI-08, part 1); the owner asked for no pull requests for now (2026-11-30). The last part of the plan's step 3.

**Goal:** show every calculation step with its units, and the authority result, on the assessment at `/runs/[runId]/assessment`.

**Interface:**

- In `types.ts`, an `Assessment` gains `calculations`, each with its inputs (name, value, unit), its steps as written, its output with its unit, and the workbook deliverable it is in, and `authority`, the value judged, the matrix row that matched, its clause and the `<Gate role>` it requires.
- The assessment shows the calculations under the verdicts, one block each: the inputs, the steps in order, the output and the workbook's name. The authority result is a block of its own: the value, the row that matched, the clause and the role.
- The fake's stored run has two calculations and an authority result.

**Acceptance tests:**

- Vitest: the fake gives the stored run's calculations and authority result; the page shows each calculation's inputs, steps and output with units, and the authority result with its row, clause and role.
- Playwright (`e2e/assessment.spec.ts`): the stored run's assessment shows its calculations and authority result.

**Ledger:** nothing new. **Neutrality:** no sector terms; neutral quantities and roles.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/runs/[runId]/assessment/` (`+page.svelte` and its test) and `e2e/assessment.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), `state.md` and a work-log entry.

**Also:** after Cancel or a saved correction in evidence review, focus returns to that observation's row (review of WP-UI-07, part 4).

**Out of scope:** opening the workbook (deliverables can't be opened yet); NO DATA blocking release in tier 3 (no tiers in the fake); the loading, error, live and decided states.

**Depends on:** WP-UI-08, part 1 (`wp/WP-UI-08-assessment-verdicts`). **Reviewer:** R3. **Size:** one branch, planned at about 300 changed lines.

### WP-UI-01, part 2: the case list

**Built** on `wp/WP-UI-01-cases`, with no pull request ([log](../log/2026/11/2026-11-30-wp-wp-ui-01-cases.md)), stacked on WP-UI-08, part 2; the owner asked for no pull requests for now (2026-11-30). Step 7 of the build order (cases), in parts: the case list, then the case page (part 3).

**Goal:** find a `<Subject>` and its case at `/cases`.

**Interface:**

- `CaseList` and `CaseSummary` in `types.ts`: the pack's word for its subject (one and many), and per case its id, identifier, subject type, pack, latest verdict, whether it awaits sign-off, and its last activity. `listCases()` gives them.
- `/cases`: the cases as a table at default density (identifier linking to the case, type, pack, latest verdict's `StatusMark`, awaiting sign-off, last activity), newest activity first, with a filter for those awaiting sign-off; the page and the shell's destination take the pack's word. With no cases, an empty state.
- The fake has three cases, among them the stored run's.

**Acceptance tests:**

- Vitest: the fake lists its cases with the pack's word; the page shows each case's identifier, type, pack, verdict, sign-off and activity, filters to those awaiting sign-off, and shows the empty state.
- Playwright (`e2e/cases.spec.ts`): the shell's Cases opens the list, and the filter narrows it.

**Ledger:** nothing new. **Neutrality:** no sector terms; the pack's word is "Case".

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/cases/` (`+page.ts`, `+page.svelte` and its test), `src/lib/ui/components/AppShell.svelte` and `e2e/cases.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the case page (part 3); filter chips by pack and type (with more packs, M2); the "New `<Subject>`" dialog, which needs the pack's subject schema; loading and error states.

**Depends on:** WP-UI-08, part 2 (`wp/WP-UI-08-assessment-calculations`). **Reviewer:** R3. **Size:** one branch, planned at about 350 changed lines.

### WP-UI-01, part 3: the case page

**Built** on `wp/WP-UI-01-case-page`, with no pull request ([log](../log/2026/12/2026-12-01-wp-wp-ui-01-case-page.md)), stacked on WP-UI-01, part 2; the owner asked for no pull requests for now (2026-11-30). Its Observations and Deliverables tabs follow in part 4.

**Goal:** a `<Subject>`'s history in one place at `/cases/[caseId]`: its evidence and runs, and what happened when.

**Interface:**

- `Case` in `types.ts`: a case's identifier, subject type and pack, its attributes as the pack names them, its timeline (evidence added, runs, verdicts and approvals, each with its time and what it points at), its evidence (name, the `<Document kind>` it was read as, pages, observations read) and its runs (question, outcome, time). `getCase(id)` gives one, or none.
- `/cases/[caseId]`: a header with the identifier, type, pack and attributes; the timeline, newest first, with the `case-history` glyph, each entry linking to its run or evidence; and tabs for Evidence (each piece linking to its review) and Runs (each linking to its run view). A case with no evidence says so.
- The case list's identifiers link to their case.
- The fake's `CASE-0142` holds the stored run and its evidence; the other two cases have no evidence yet.
- Proposed endpoint for the backend: `GET /api/cases/{case_id}`.

**Acceptance tests:**

- Vitest: the fake gives a case with its timeline, evidence and runs, and none for an unknown id; the page shows the header, the timeline newest first with its links, each tab's items with their links, and the empty state.
- Playwright (`e2e/cases.spec.ts`): from the list to `CASE-0142`, then from its Runs tab to the run view.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/cases/` (`+page.svelte`, `cases.test.ts`, `[caseId]/` with its page and test) and `e2e/cases.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), `state.md` and a work-log entry.

**Out of scope:** the Observations and Deliverables tabs (part 4); the classification banner (not built yet); "Add evidence" with camera capture; compact rails in the Runs tab; the loading, error, live and sealed states.

**Depends on:** WP-UI-01, part 2 (`wp/WP-UI-01-cases`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### WP-UI-01, part 4: the case's observations and deliverables

**Built** on `wp/WP-UI-01-case-tabs`, with no pull request ([log](../log/2026/12/2026-12-01-wp-wp-ui-01-case-tabs.md)), stacked on WP-UI-01, part 3; the owner asked for no pull requests for now (2026-11-30). The last part of step 7 (cases).

**Goal:** the case page's Observations and Deliverables tabs, at `/cases/[caseId]`.

**Interface:**

- A `Case` gains its `observations`, each with the evidence and box it was read from, the parameter, the value and unit, and the rule that judged it with its verdict, and its `deliverables`, as file cards (`FileInfo`).
- Observations: a compact table (parameter, value and unit linking to its evidence box, rule applied, verdict). Deliverables: the run's deliverables as file cards.
- The fake's `CASE-0142` joins its evidence's observations with the stored run's verdicts, and takes its deliverables from the stored run's receipt, so neither is written twice.

**Acceptance tests:**

- Vitest: the fake gives `CASE-0142`'s observations with their rules and verdicts, and its deliverables; the page shows both tabs with their links and cards.
- Playwright (`e2e/cases.spec.ts`): from `CASE-0142`'s Observations tab to an evidence box.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/cases/[caseId]/` (`+page.svelte` and its test) and `e2e/cases.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), `state.md` and a work-log entry.

**Out of scope:** revision cards with each version's diff (one version per deliverable in the fake); opening a deliverable; "Add evidence".

**Depends on:** WP-UI-01, part 3 (`wp/WP-UI-01-case-page`). **Reviewer:** R3. **Size:** one branch, planned at about 300 changed lines.

### WP-UI-04, part 1: the Sovereignty page

**Built** on `wp/WP-UI-04-sovereignty`, with no pull request ([log](../log/2026/12/2026-12-01-wp-wp-ui-04-sovereignty.md)), stacked on WP-UI-01, part 4; the owner asked for no pull requests for now (2026-11-30). Step 8 of the build order; the compact sovereignty view on receipts, the live count and the pitch demo's first step follow in part 2.

**Goal:** show that nothing is leaving the building, at `/sovereignty`.

**Interface:**

- `Sovereignty` in `types.ts`: the external connections counted (none given when the egress monitor isn't running) and when it last sampled; the canary's last result and time; the surface audit, each surface with its verdict, and when it ran; whether outbound traffic is denied by default; and any connector or web broker switched on, with where it may reach. `getSovereignty()` gives it.
- `/sovereignty`: the sovereignty view, large: the count with the `sovereignty` glyph (`globe-simple-x`), the canary's result and the last sample's time; the surface audit as a list with each verdict's `StatusMark`; the default-deny state; connectors switched on, in amber with their destinations. A monitor that isn't running says "could not check", never zero.
- The shell gets a Sovereignty destination, and the egress indicator links to the page.
- The icon registry follows the design system: `sovereignty` is `globe-simple-x`, and `subject` is `cube-focus` (`cube` is banned).
- The fake: no external connections, the canary blocked, every surface passing, default deny on, no connectors.

**Acceptance tests:**

- Vitest: the fake gives its sovereignty; the page shows the count, the canary, the audit and the firewall, says "could not check" without a count, and shows a connector in amber.
- Playwright (`e2e/sovereignty.spec.ts`): the shell's Sovereignty opens the page, with no external connections and the canary blocked.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/sovereignty/` (`+page.ts`, `+page.svelte` and its test), `src/lib/ui/components/AppShell.svelte`, `EgressIndicator.svelte`, `src/lib/ui/icons/registry.json` and `e2e/sovereignty.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the compact view on receipts, the live count and polling, Admin's re-running of the canary and the audit, and the pitch demo's first step (part 2); the loading state.

**Depends on:** WP-UI-01, part 4 (`wp/WP-UI-01-case-tabs`). **Reviewer:** R3. **Size:** one branch, planned at about 350 changed lines.

### WP-UI-04, part 2: sovereignty kept live, on receipts, and the pitch demo's first step

**Built** on `wp/WP-UI-04-sovereignty-live`, with no pull request ([log](../log/2026/12/2026-12-01-wp-wp-ui-04-sovereignty-live.md)), stacked on WP-UI-04, part 1; the owner asked for no pull requests for now (2026-11-30). The last part of step 8.

**Goal:** the sovereignty facts kept current wherever they show, the compact view on every receipt, and the pitch demo as a browser test, starting with its first step.

**Interface:**

- A live sovereignty store asks the data source every 3 seconds while anything shows it and the tab is in view, and stops when nothing does or the tab is hidden; a tab shown again asks at once. The Sovereignty page's count and last sample follow it, and a wrapper gives the egress pill in each top bar the live count; the pill itself stays presentational, as its caller polls.
- The receipt strip's external-calls line is the compact sovereignty view: the `sovereignty` glyph and the count, linking to the Sovereignty page.
- `e2e/pitch-demo.spec.ts`, the pitch demo script as a browser test (ADR-0035 §13), with its first step: the Sovereignty page shows no external connections, the canary blocked and every surface passing.

**Acceptance tests:**

- Vitest: the store asks on a 3-second beat while watched and stops when not, or while the tab is hidden; the wrapper shows the live count; the receipt strip links its count to the Sovereignty page.
- Playwright: the pitch demo's first step; the egress pill shows 0 in a top bar.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/lib/ui/sovereignty.svelte.ts` and its test, `src/lib/ui/components/LiveEgress.svelte` and its test, `ReceiptStrip.svelte`, the pages that show the egress pill, `src/routes/sovereignty/+page.svelte`, and `e2e/pitch-demo.spec.ts`, all under `apps/web/`.

**Docs:** this page, [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** Admin's re-running of the canary and the audit (they need the server's actions and a person's role in the session); the demo's later steps, added as their screens are built.

**Depends on:** WP-UI-04, part 1 (`wp/WP-UI-04-sovereignty`). **Reviewer:** R3. **Size:** one branch, planned at about 300 changed lines.

### WP-UI-13, part 1: the pack registry

**Built** on `wp/WP-UI-13-pack-registry`, with no pull request ([log](../log/2026/12/2026-12-01-wp-wp-ui-13-pack-registry.md)), stacked on WP-UI-04, part 2; the owner asked for no pull requests for now (2026-11-30). Step 10 of the build order, the first of M2; step 9, knowledge, waits, as the owner decided (2026-11-25). The switcher (part 2) and the pack detail (part 3) follow.

**Goal:** the installed packs, whether each can be trusted, and which are active, at `/packs`.

**Interface:**

- `Pack` in `types.ts`: id, title, kind (sector or cross-sector), version, risk tier, its signatures (author and approver), its tests (passed, and the names of any failing), whether it is active, and the packs it depends on. `listPacks()` gives them; `setPackActive(id, active)` switches one and gives back the pack and the ledger entry it wrote (`pack.activate` or `pack.deactivate`). Activating a pack without its approver's signature, with a failing test or with a missing dependency is refused, saying why (§7.1).
- `/packs`: the packs as a table at default density (the `pack` glyph and title, kind, version, risk tier, signatures, tests, active, dependencies). Activate and Deactivate ask for confirmation first, naming the ledger entry they write, and a refusal shows as an error with its reason. They show to an Admin only; the server decides in the end.
- The shell gets a Packs destination.
- The fake has four packs: Core, active; one ready to activate; one without its approver's signature; one with a failing test.

**Acceptance tests:**

- Vitest: the fake lists its packs, activates one and gives the ledger entry, and refuses the unsigned and the failing ones with their reasons; the page shows each column, confirms before activating, and shows a refusal.
- Playwright (`e2e/packs.spec.ts`): the shell's Packs opens the registry, and activating the ready pack asks, then shows it active with its ledger entry.

**Ledger:** the backend writes `pack.activate` and `pack.deactivate`; the fake numbers them after the stored run's entry. **Neutrality:** no sector terms; the packs' names are neutral.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/packs/` (`+page.ts`, `+page.svelte` and its test), `src/lib/ui/components/AppShell.svelte` and `e2e/packs.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the switcher (part 2); the pack detail (part 3); installing or upgrading a pack (later); tests running live on activation.

**Depends on:** WP-UI-04, part 2 (`wp/WP-UI-04-sovereignty-live`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### WP-UI-13, part 2: the pack switcher

**Built** on `wp/WP-UI-13-pack-switcher`, with no pull request ([log](../log/2026/12/2026-12-01-wp-wp-ui-13-pack-switcher.md)), stacked on WP-UI-13, part 1; the owner asked for no pull requests for now (2026-11-30). The pack detail follows in part 3.

**Goal:** switch the working pack live, with no restart and no code change, so the labels across the screens follow the chosen pack.

**Interface:**

- A `Pack` gains its `vocabulary`, for now its word for the subject (one and many). `getWorkingPack()` gives the working pack and `setWorkingPack(id)` switches it, refusing a pack that isn't active. The case list's word for its subject is the working pack's.
- A working-pack store: switching asks the data source, reloads the pages' data in the new vocabulary, and only then swaps the shell's labels, so no screen shows two vocabularies; a switch that fails leaves the previous pack.
- The switcher, at the top of the sidebar: the working pack's title and risk tier; with more than one active pack, a menu to choose one. The shell's subject destination takes the working pack's word, and the page crossfades once on a switch (`slow`, at most 120 ms under reduced motion).
- Activating or deactivating a pack in the registry refreshes the switcher's list.

**Acceptance tests:**

- Vitest: the fake switches the working pack and the case list follows its word, and refuses an inactive pack; the store reloads before it swaps; the switcher shows the title alone with one active pack and a menu with more.
- Playwright (`e2e/packs.spec.ts`): activating Batch checks and choosing it in the switcher turns the shell's Cases into Batches, and the case list's title with it.

**Ledger:** nothing new. **Neutrality:** no sector terms; the packs' words are neutral.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/working-pack.svelte.ts` and its test, `src/lib/ui/components/PackSwitcher.svelte` and its test, `AppShell.svelte`, `src/routes/packs/+page.svelte` and `e2e/packs.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the rest of a pack's vocabulary (document kinds, intents) as screens come to use it; the pack detail (part 3).

**Depends on:** WP-UI-13, part 1 (`wp/WP-UI-13-pack-registry`). **Reviewer:** R3. **Size:** one branch, planned at about 400 changed lines.

### WP-UI-13, part 3: the pack detail

**Built** on `wp/WP-UI-13-pack-detail`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-13-pack-detail.md)), stacked on WP-UI-13, part 2; the owner asked for no pull requests for now (2026-11-30). The last part of step 10: step 10 is built.

**Goal:** what one pack contains and proves, at `/packs/[packId]`.

**Interface:**

- `PackDetail` in `types.ts`: a `Pack` with its locales, minimum profile and hash, its rules (id, parameter, limits, clause, effective date, last fired), its calculators (name, inputs, output), its named tests with their results, and its versions (version, hash, signers, ledger position). `getPack(id)` gives one, or none.
- `/packs/[packId]`: a header with the title, version, risk tier, locales and minimum profile; tabs for Rules (a compact table with `pack@version` and the hash), Vocabulary, Calculators, Tests (a failing test named) and Versions. A tab with nothing in it says so.
- The registry's pack titles open their detail.
- The fake's Core detail is built from what it already holds: the stored run's rules and calculations, and its pack hash.

**Acceptance tests:**

- Vitest: the fake gives Core's detail with its rules, calculators, tests and versions, and none for an unknown id; the page shows the header and each tab, and an empty tab says so.
- Playwright (`e2e/packs.spec.ts`): from the registry to Core's detail, and its Versions tab.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/packs/` (`+page.svelte`, `[packId]/` with its page and test) and `e2e/packs.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), `state.md` and a work-log entry.

**Out of scope:** installing or upgrading a pack (later); tests running live; Pack Studio's editing (step 13).

**Depends on:** WP-UI-13, part 2 (`wp/WP-UI-13-pack-switcher`). **Reviewer:** R3. **Size:** one branch, planned at about 400 changed lines.

### WP-UI-15, part 1: users and their access roles

**Built** on `wp/WP-UI-15-users`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-15-users.md)), stacked on WP-UI-13, part 3; the owner asked for no pull requests for now (2026-11-30). Step 11 of the build order, "the second person". The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source, with no change to sign-in or to the session's role checks. Part 2 adds the packs' names for the roles.

**Goal:** who holds which access role, and who can't sign in, at `/admin/users/access`.

**Interface:**

- `AccessRole` in `types.ts`: the plan's eight access roles (§7.3): Admin, Author, Reviewer, Viewer, Auditor, Pack Author, Pack Approver and Skill Approver. `UserAccess`: a person's id, name and email, their access roles, the groups they're in, their last sign-in and whether they're locked. `listAccess()` gives everyone. `setAccessRoles(id, roles)` and `setLocked(id, locked)` change one person and give back the person and the `config.change` ledger entry written. Taking Admin from the last unlocked Admin, or locking them, is refused, saying why.
- `/admin/users/access`, a third tab beside People's Overview and Groups: the people as a table at default density (name and email, access roles, groups, last sign-in, locked). Each row's Edit roles opens a dialog with the eight roles as checkboxes. Lock and Unlock ask first, naming the ledger entry. The entry written, or the refusal's reason, shows on the page, as on the pack registry.
- The account's own role (`admin`, `user` or `pending`), which sign-in and the admin pages' guard read, stays as it is. A person's access roles start from it (an admin is an Admin, a user an Author) until changed.

**Acceptance tests:**

- Vitest: the fake lists each person's access, sets roles and locks with a ledger entry, and refuses taking Admin from, or locking, the last unlocked Admin; the tab shows each column, saves roles from the dialog, asks before locking, and shows a refusal.
- Playwright (`e2e/users.spec.ts`): from People to Access roles; giving a person the Reviewer role shows it in their row, with the ledger entry.

**Ledger:** the backend writes `config.change`; the fake numbers it after the stored run's entry, as it numbers packs' entries. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/admin/users/[tab]/` (`+page.ts`, `+page.svelte`), `src/lib/ui/components/` (the access table and its test) and `e2e/users.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), `state.md` and a work-log entry.

**Out of scope:** the packs' names for the roles, and the read-only map of each active pack's role names onto the core roles (part 2); resetting a password (the Overview's edit dialog already sends a new one); the session carrying access roles and the shell filtering its destinations by them, which wait for the accounts backend (WP-ID-02).

**Depends on:** WP-UI-13, part 3 (`wp/WP-UI-13-pack-detail`). **Reviewer:** R3. **Size:** one branch, planned at about 400 changed lines.

### WP-UI-15, part 2: the packs' names for the roles

**Built** on `wp/WP-UI-15-role-names`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-15-role-names.md)), stacked on WP-UI-15, part 1; the owner asked for no pull requests for now (2026-11-30).

**Goal:** the roles in the working pack's words, and how each active pack names them, at `/admin/users/roles` (web-screens.md: "Packs rename them; the UI always shows the pack's label").

**Interface:**

- A `Pack`'s `vocabulary` gains `roles`: its names for any of the core access roles, such as its `<Gate role>` for Reviewer. A role it doesn't name keeps the core name.
- The Access roles tab and its dialog show the working pack's names; the dialog gives the core role under a renamed one.
- `/admin/users/roles`, a read-only Role names tab beside Access roles: a row per core role and a column per active pack, each cell that pack's name for the role.
- The fake: Core keeps the core names; Batch checks names its Reviewer "Release reviewer", Document checks "Document checker" and Dimension checks "Part checker".

**Acceptance tests:**

- Vitest: the fake's packs carry their names; the access list shows the working pack's name for a role; the role map has a column per active pack, with a pack's own name where it renames a role and the core name where it doesn't.
- Playwright (`e2e/users.spec.ts`): after Batch checks is activated, People's Role names shows its name for the Reviewer.

**Ledger:** nothing new. **Neutrality:** no sector terms; the packs' names for the roles are neutral.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/` (`AccessList.svelte`, a role map and their tests), `src/routes/admin/users/[tab]/` and `e2e/users.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** other screens taking the pack's names for roles, such as the sign-off panel's `<Gate role>` (WP-UI-10, next); editing a pack's names, which is Pack Studio's (step 13).

**Depends on:** WP-UI-15, part 1 (`wp/WP-UI-15-users`). **Reviewer:** R3. **Size:** one branch, planned at about 300 changed lines.

### WP-UI-10, part 1: the approval queue

**Built** on `wp/WP-UI-10-approvals`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-10-approvals.md)), stacked on WP-UI-15, part 2; the owner asked for no pull requests for now (2026-11-30). Step 11 of the build order, its second half. Part 2 brings the sign-off panel's maker-checker, two-person and authority states.

**Goal:** every pending approval the signed-in person may see, oldest first, at `/approvals`.

**Interface:**

- `Approval` in `types.ts`: the run, what is waiting (the run's question, and its subject's identifier when there is one), the pack it was asked under (a `RunPack`: its name and version, and its names for the roles it renames), the classification when there is one, the gate role that must decide (an `AccessRole`, shown in that pack's name for it), who asked for it, since when (the time the run reached the gate), its state (pending, needs a second person, or needs a higher gate role), whether it's for the signed-in person to decide (they hold the gate role) and whether they asked for it. `listApprovals()` gives an `ApprovalQueue`: the approvals, oldest first, and the person's access roles that were checked.
- `/approvals`: a table at comfortable density (what, pack, classification, gate role, requested by, waiting since, state), shown as All, For me to decide or I asked for. What opens the run's sign-off page. When nothing waits, the page says so and names the roles it checked.
- The shell gets an Approvals destination with the `sign-off` glyph.
- The fake: a run waiting at the gate is a pending approval for a Reviewer, asked for by whoever started it; a decided run leaves the queue.

**Acceptance tests:**

- Vitest: the fake lists a run at the gate as pending, asked for by its starter, and drops it once decided; the page shows each column, filters to what's for the person and what they asked for, links each one to its sign-off page, and says when nothing waits, naming the roles checked.
- Playwright (`e2e/approvals.spec.ts`): a run that reaches the gate shows in the shell's Approvals, and its link opens the sign-off page.

**Ledger:** nothing new; deciding is the sign-off page's. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/approvals/` (`+page.ts`, `+page.svelte` and its test), `src/lib/ui/components/AppShell.svelte` and `e2e/approvals.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the panel's maker-checker, two-person and authority states (part 2); a pending count on the destination, and new requests arriving live; routing by the policy engine (§7.4, no WP id yet).

**Depends on:** WP-UI-15, part 2 (`wp/WP-UI-15-role-names`). **Reviewer:** R3. **Size:** one branch, planned at about 400 changed lines.

### WP-UI-10, part 2: maker-checker in the sign-off panel

**Built** on `wp/WP-UI-10-maker-checker`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-10-maker-checker.md)), stacked on WP-UI-10, part 1; the owner asked for no pull requests for now (2026-11-30). Part 3 brings the two-person and authority states.

**Goal:** a person can't approve work they started when the pack needs a second person (web-screens.md, the sign-off panel's M2 states: "you started this run, so someone else must approve").

**Interface:**

- `Gate` in `types.ts`, on a run's `SignOffRequest`: the gate role that must decide, who started the run, and whether maker-checker applies. `decide` refuses its starter's approval when it applies, saying why; withholding and returning stay theirs.
- The sign-off panel, told who is signed in: when maker-checker applies and they started the run, it says so and keeps Approve disabled. It names the gate role in the words of the pack the run was asked under, which the `Gate` carries ([the follow-ups' fix](#fix-each-runs-own-pack-and-pack-studios-second-person)).
- The approval queue: under maker-checker, a run the person started isn't theirs to decide, whatever their roles.
- The fake, standing in for the policy engine (§7.4): maker-checker applies to a run asked while the working pack is tier 2 or above (§4.5 makes it always-on at tier 3), so the demo's second sector pack needs a second person. Under Core (tier 1) nothing changes.

**Acceptance tests:**

- Vitest: a run asked under Batch checks carries the gate with maker-checker, refuses its starter's approval and isn't theirs to decide in the queue; under Core the gate has no maker-checker; the panel shows the starter's state with Approve disabled, and is as before without one.
- Playwright (`e2e/approvals.spec.ts`): with Batch checks the working pack, the run's starter is told someone else must approve.

**Ledger:** nothing new; a refused approval writes nothing. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/SignOffPanel.svelte` and its test, the two pages that dock it (`src/routes/c/[id]/`, `src/routes/runs/[runId]/`) and `e2e/approvals.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the two-person and authority states (part 3); a second person signing in during the demo (step 15); the policy engine itself.

**Depends on:** WP-UI-10, part 1 (`wp/WP-UI-10-approvals`). **Reviewer:** R3. **Size:** one branch, planned at about 350 changed lines.

### WP-UI-10, part 3: the two-person and authority states

**Built** on `wp/WP-UI-10-gate-states`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-10-gate-states.md)), stacked on WP-UI-10, part 2; the owner asked for no pull requests for now (2026-11-30). The last part of step 11: step 11 is built.

**Goal:** the sign-off panel's other two M2 states: "approved once, waiting for a second person" (two-person rule) and "this needs a higher `<Gate role>`" (authority, demo step 4).

**Interface:**

- A `Gate` gains who has approved so far under the two-person rule, and the authority rule's result (`AuthorityResult`) when one routes the approval to a higher role. Under the two-person rule `decide`'s first approval doesn't release: the run stays at the gate and announces the approval; the same person can't give the second. Under an authority result the approval waits for the higher role, so `decide` refuses to release; withholding and returning still work.
- The sign-off panel: "Approved once, by Asha Rao; yours is the second approval", or for that person "You approved this once; it waits for a second person", with Approve disabled. Under authority: "This needs a higher role: Approver", with the rule, its clause and the matrix row that matched, and Approve disabled.
- The approval queue: the state says "Needs a second person" or "Needs a higher role: Approver".
- The fake, as it does for its other demo runs, picks these by the question: one asking for two people plays under the two-person rule; one about the batch size carries the stored run's authority result (R7).

**Acceptance tests:**

- Vitest: under the two-person rule, the first approval holds the run at the gate with the approver named, the same person's second is refused, and another person's releases it; under authority, the release is refused and withholding works; the queue shows each state; the panel shows each state, for the first approver and for anyone else.
- Playwright (`e2e/approvals.spec.ts`): a question about the batch size reaches the gate needing a higher role.

**Ledger:** nothing new; the backend records each approval as `approval.decision`. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/SignOffPanel.svelte` and its test, `src/routes/approvals/` (`+page.svelte` and its test) and `e2e/approvals.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** who holds a higher role (the session carries access roles only); routing by the policy engine; delegation (WP-UI-18, later).

**Depends on:** WP-UI-10, part 2 (`wp/WP-UI-10-maker-checker`). **Reviewer:** R3. **Size:** one branch, planned at about 350 changed lines.

### WP-UI-12, part 1: the ledger

**Built** on `wp/WP-UI-12-ledger`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-12-ledger.md)), stacked on WP-UI-10, part 3; the owner asked for no pull requests for now (2026-11-30). Step 12 of the build order, "proof". The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source. Part 2 adds the filters and new entries arriving live; part 3 the evidence-pack export.

**Goal:** read the hash chain at `/ledger`: every recorded action, in order, with its hashes, and whether the chain is intact.

**Interface:**

- `LedgerRecord` in `types.ts`, as the [ledger](ledger.md#entries) records an entry: its sequence, time, type, actor, run and case, input and output hashes, refs, the previous entry's hash and its own, and whether a signed checkpoint covers it. `listLedger()` gives a `LedgerView`: the latest entries in order, the chain's state (intact up to an entry, broken at one, or not checked) and the latest checkpoint.
- `/ledger`: the chain status line, then the entries as a compact table (sequence, time with zone, actor, type, run, input and output hash, the previous hash linking to the entry before, sealed). A row opens inline to its hashes in full, in groups of four, and its refs. `?at=` opens with that entry open. A broken entry is a `stop` row, never hidden.
- The shell gets a Ledger destination with the `ledger` glyph.
- The fake keeps its own chain, hashed as the ledger hashes (SHA-256 of the canonical fields): a slice ending at the stored run's decision (1042), with a checkpoint, then the entries this source writes when a pack or a person's access changes. Only entry types the ledger already documents are used. The checkpoint's key id is plainly fake (`'4ce0'.repeat(16)`): a random-looking one reads as a secret to the secrets scan ([ADR-0047](../adr/0047-ignore-one-gitleaks-finding-on-stand-in-data.md)).

**Acceptance tests:**

- Vitest: the fake's chain links each entry to the one before by hash, ends at 1042, is intact, and grows when a pack is activated; the page shows the status line and each column, opens a row to its full hashes and refs, opens `?at=`'s entry, and shows a broken entry as a `stop` row.
- Playwright (`e2e/ledger.spec.ts`): the shell's Ledger shows the chain intact, and the stored run's decision opens to its refs.

**Ledger:** nothing new is written; this reads it. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/ledger/` (`+page.ts`, `+page.svelte` and its test), `src/lib/ui/components/AppShell.svelte` and `e2e/ledger.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** filters and live entries (part 2); the evidence-pack export (part 3); paging back through older entries and virtualising the table, which the fake's short chain doesn't need yet; signed checkpoints' list (WP-UI-23, later).

**Depends on:** WP-UI-10, part 3 (`wp/WP-UI-10-gate-states`). **Reviewer:** R3. **Size:** one branch, planned at about 420 changed lines.

### WP-UI-12, part 2: the ledger's filters

**Built** on `wp/WP-UI-12-ledger-filters`, with no pull request ([log](../log/2026/12/2026-12-02-wp-wp-ui-12-ledger-filters.md)), stacked on WP-UI-12, part 1; the owner asked for no pull requests for now (2026-11-30).

**Goal:** narrow the ledger to one kind of entry, one run, one case or one pack (web-screens.md, `/ledger`: "filter chips by entry group (Appendix B: run, decisions, calls, evidence, sign-off, packs, skills, administration), run, case and pack").

**Interface:**

- A `LedgerRecord` gains its entry group, one of Appendix B's eight, which the backend gives with each entry.
- `/ledger` filters by group, run, case and pack, each a select; the filters live in the address (`?group=`, `?run=`, `?case=`, `?pack=`, beside `?at=`), so a filtered view can be shared and the back button undoes a filter. With nothing matching, the page names the filters and offers every entry again.
- The fake gives each of its entry types a group: identity entries, `config.change` and checkpoints are administration, file entries evidence, `approval.decision` sign-off, and pack entries packs.

**Acceptance tests:**

- Vitest: the fake's entries carry their groups; the page shows only the entries matching the address's filters, and names them when none match.
- Playwright (`e2e/ledger.spec.ts`): choosing the Sign-off group leaves the stored run's decision and puts the filter in the address.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/ledger/` (`+page.ts`, `+page.svelte`, `ledger.test.ts`) and `e2e/ledger.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), `state.md` and a work-log entry.

**Out of scope:** new entries arriving live, paging back and virtualising (they come with the server's paged ledger); the evidence-pack export (part 3).

**Depends on:** WP-UI-12, part 1 (`wp/WP-UI-12-ledger`). **Reviewer:** R3. **Size:** one branch, planned at about 250 changed lines.

### WP-UI-12, part 3: the evidence-pack export

**Built** on `wp/WP-UI-12-evidence-pack`, with no pull request ([log](../log/2026/12/2026-12-07-wp-wp-ui-12-evidence-pack.md)), stacked on WP-UI-12, part 2; the owner asked for no pull requests for now (2026-11-30). The last part of WP-UI-12; the verification page (WP-UI-11) follows.

**Goal:** from a released run's receipt, export an evidence pack an auditor can verify without 4CE running (web-screens.md, evidence-pack export; §7.16).

**Interface:**

- `EvidencePack` in `types.ts`: the zip's name, what it holds (the deliverables, the run's ledger slice, the rule pack and its hash, the model ids, the verification report, the standalone verifier), its classification and size, and the policy's decision (allowed, or denied naming the policy and why). `getEvidencePack(runId)` gives one for a decided run. `exportEvidencePack(runId)` builds it, writes an `export` ledger entry, and gives the zip's file card and the entry; a denied export is refused.
- The run view's receipt gets Export evidence pack, opening a dialog: what the zip holds, its classification and size, and one Export button; once exported, the zip's file card with its hash, and the ledger entry. A denied export names the policy and why, and Export stays disabled.
- The fake builds the manifest from the run's receipt and its entries in the chain, and denies a withheld run. The zip itself is the backend's (§7.16, Phase 2): the file card shows it, with nothing to download yet.

**Acceptance tests:**

- Vitest: the stored run's pack lists its deliverable, ledger slice (1041 to 1042), Core with its hash and the models, and is allowed; exporting writes an `export` entry and gives a zip's file card; a withheld run's export is denied; the dialog lists the contents, exports to a file card with the entry, and shows a denial.
- Playwright (`e2e/ledger.spec.ts`): from the stored run's receipt, exporting shows the zip's file card, and the ledger then holds the `export` entry.

**Ledger:** the backend writes `export`; the fake numbers it after its last entry. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/lib/ui/components/` (`ReceiptStrip.svelte`, an evidence-pack dialog and its test), `src/routes/runs/[runId]/+page.svelte` and `e2e/ledger.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** building and downloading the zip, and the standalone verifier (§7.16, Phase 2, no WP id); the chat's receipt (the run view's is enough for the demo); the export from the case page.

**Depends on:** WP-UI-12, part 2 (`wp/WP-UI-12-ledger-filters`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### WP-UI-11, part 1: the verification page

**Built** on `wp/WP-UI-11-verify`, with no pull request ([log](../log/2026/12/2026-12-07-wp-wp-ui-11-verify.md)), stacked on WP-UI-12, part 3; the owner asked for no pull requests for now (2026-11-30). The last of step 12. The QR codes on deliverables that open it wait for the owner's go; until then the page opens from its address.

**Goal:** whether a released text is in the ledger, unchanged, and when and by whom it was released, at `/verify/[fingerprint]` (web-screens.md, demo step 5).

**Interface:**

- `Verification` in `types.ts`: the fingerprint; the result (released and unchanged, no record, or could not check); the release's ledger entry; the chain checked from that entry; the latest signed checkpoint; and, for a signed-in person, the release (run, subject, approver and time). `verifyRelease(fingerprint, at?)` gives one; `at` is the ledger position the code carries, and a release found elsewhere is no record at that position.
- `/verify/[fingerprint]?at=`: one large result (`signature-verified` and "Released, unchanged" in `ok`, "No record of this fingerprint" in `stop`, or "Could not check"); the fingerprint in full, in groups of four, with Copy; the ledger entry, the chain from it, and whether a signed checkpoint covers it yet; the run, subject, approver and time; a broken chain as a `stop` row ("entry N was changed after it was written"). A malformed fingerprint says so, without asking. It reads well at tablet width.
- The fake knows its released runs' fingerprint, released at entry 1042.

**Acceptance tests:**

- Vitest: the fake finds the stored run's release at 1042 with its details, and gives no record for another fingerprint or another position; the page shows each result, the fingerprint in groups of four, the entry and chain, the release's details, a broken chain and a malformed fingerprint.
- Playwright (`e2e/verify.spec.ts`): the stored run's fingerprint at 1042 is released, unchanged, and links to its run.

**Ledger:** nothing new; this reads it. **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/verify/[fingerprint]/` (`+page.ts`, `+page.svelte` and its test) and `e2e/verify.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the QR codes on deliverables (§7.16, waiting for the owner); opening the page signed out, which would change the sign-in guard (the spec's open question; the owner's go-ahead excluded sign-in changes; since built, in [part 2](#wp-ui-11-part-2-the-verification-page-signed-out)); checking a checkpoint's signature in the browser.

**Depends on:** WP-UI-12, part 3 (`wp/WP-UI-12-evidence-pack`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### WP-UI-14, part 1: Pack Studio's home and draft workspace

**Built** on `wp/WP-UI-14-studio`, with no pull request ([log](../log/2026/12/2026-12-07-wp-wp-ui-14-studio.md)), stacked on WP-UI-11, part 1; the owner asked for no pull requests for now (2026-11-30). Step 13 of the build order, Pack Studio v1; the owner agreed on 2026-12-07 to build it as UI on the fake source. Part 2 is the rule editor, part 3 saving and signing a version.

**Goal:** pick a pack to change and work on its draft, with its tests always in view (web-screens.md, `/studio` and `/studio/[packId]`; demo step 6).

**Interface:**

- In `types.ts`: a `StudioRule` (id, parameter, type, unit and, for a band rule, its bands: each one's upper limit, verdict, clause and disposition; the last band has no limit); a `PackTest` (a value for a rule, the verdict it should get, and the verdict it got); a `Draft` (the pack, its base version and hash, its rules and tests, and what changed against the base). `listStudio()` gives the packs the person may author, each with its signed version and any open draft, and whether they hold Pack Author. `startDraft(packId)` starts one from the signed version (refused without Pack Author); `getDraft(packId)` gives it.
- `/studio`: the packs, each with its signed version and its draft (base version, changes, failing tests), and "Start a draft from version N" or "Continue the draft". Without Pack Author, it says the role is needed, in the working pack's words. The pack registry links to it.
- `/studio/[packId]`: tabs for Rules and Tests; a test panel beside them, each test with its verdict mark and whether it passes; the changes against the base version, or "No changes yet".
- The fake: Core's band rules (R2 and R3) and six tests, all passing at the signed limits. Core's test count becomes those six.

**Acceptance tests:**

- Vitest: the fake lists the packs for a Pack Author and none otherwise, starts a draft equal to its base with every test passing, and refuses a draft without the role; the home shows each pack and its action, and the role needed; the workspace shows the rules, the tests with their results, and "No changes yet".
- Playwright (`e2e/studio.spec.ts`): given Pack Author in People, Pack Studio starts a draft of Core with its tests passing.

**Ledger:** nothing yet; signing writes the entry (part 3). **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/studio/` (the home, `[packId]/` and their tests), `src/routes/packs/+page.svelte` and `e2e/studio.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** editing a rule (part 2); signing (part 3); the Vocabulary and Calculators tabs (read on the pack detail for now) and adding or editing tests; rule types other than bands; the pack's units registry; the Pack Studio service (Phase 2, no WP id).

**Depends on:** WP-UI-11, part 1 (`wp/WP-UI-11-verify`). **Reviewer:** R3. **Size:** one branch, planned at about 420 changed lines.

### WP-UI-14, part 2: the rule editor

**Built** on `wp/WP-UI-14-rule-editor`, with no pull request ([log](../log/2026/12/2026-12-07-wp-wp-ui-14-rule-editor.md)), stacked on WP-UI-14, part 1; the owner asked for no pull requests for now (2026-11-30).

**Goal:** change one rule, a band's limit, and see at once which tests pass or fail (web-screens.md, `/studio/[packId]/rules/[ruleId]`; demo step 6's edit).

**Interface:**

- `setBandLimit(packId, ruleId, band, upTo)` changes one band's limit in the draft and gives back the draft, its tests rerun. A limit that isn't a number, or that doesn't sit between its neighbours' limits (the bands would overlap or leave a gap), is refused as a `FieldError` on the limit; so is a rule that isn't a band rule, and the last band, which has no limit.
- `/studio/[packId]/rules/[ruleId]`: the rule's parameter and type; one row per band with its limit and unit, verdict mark, clause and disposition, the limits editable and applied with Apply; the rule's tests beside it with the verdict each got; the rule's changes against the signed version as marks (the old limit struck through, the new one beside it). A refused limit says why on its field.
- The workspace's band rules link to their editor.

**Acceptance tests:**

- Vitest: raising R2's limit keeps its tests passing and records the change; lowering it past a test's value fails that test, named; a limit out of order, not a number, or on a band without one is refused; the editor shows each band, applies a limit, shows the tests and the change, and a refusal on the field.
- Playwright (`e2e/studio.spec.ts`): in a draft of Core, R2's limit raised to 90 % keeps the tests passing and shows 85 % → 90 %; lowered to 75 %, two tests fail, named.

**Ledger:** nothing; a draft isn't recorded until it's signed (part 3). **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/studio/[packId]/` (`+page.svelte`, and `rules/[ruleId]/` with its page and test) and `e2e/studio.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** adding or removing bands, changing a band's verdict, clause or disposition; rule types other than bands; signing (part 3).

**Depends on:** WP-UI-14, part 1 (`wp/WP-UI-14-studio`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### WP-UI-14, part 3: saving and signing a version

**Built** on `wp/WP-UI-14-sign`, with no pull request ([log](../log/2026/12/2026-12-07-wp-wp-ui-14-sign.md)), stacked on WP-UI-14, part 2; the owner asked for no pull requests for now (2026-11-30). The author's signature; the Pack Approver's, which makes a version installable, comes in a later part.

**Goal:** turn a draft whose tests all pass into a new version signed by its author, recorded in the ledger (web-screens.md, `/studio/[packId]/sign`; demo step 6's last step).

**Interface:**

- `signDraft(packId, version)` signs the draft as a new version by its author and gives its version, hash and ledger entry. It's refused when nothing changed, when a test fails (naming it), or without Pack Author; a version that isn't three numbers or doesn't come after the base is refused as a `FieldError`. The draft closes, and the version joins the pack's versions, signed by its author and waiting for an approver.
- `/studio/[packId]/sign`: the draft's changes; the test summary (all must pass, a failing one named); the new version, proposed as the next minor one; Sign. Once signed: the version, its hash, and a link to its ledger entry, with the note that it becomes installable once a Pack Approver signs it. The workspace links to it.
- The fake writes the signature as a `pack.sign` entry (refs: pack, version, role), with the version's hash in its outputs. The ledger doesn't document a type for this yet; `pack.sign` is the fake's proposal, for WP-PK-03 to settle.

**Acceptance tests:**

- Vitest: the fake signs a changed draft whose tests pass as 1.1.0, writes a `pack.sign` entry and lists the version on the pack, signed by its author; it refuses an unchanged draft, a failing test, and a version that isn't after the base; the page shows the changes, the tests, the proposed version, signs, and shows the version, hash and entry, and blocks signing on a failing test.
- Playwright (`e2e/studio.spec.ts`): R2's limit raised to 90 %, then Save and sign gives version 1.1.0 and its ledger entry, which the ledger shows as `pack.sign`.

**Ledger:** `pack.sign` (proposed; see above). **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/studio/[packId]/` (`+page.svelte`, and `sign/` with its page and test) and `e2e/studio.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** the Pack Approver's signature with the typed word `approve` (a later part); installing or activating the new version; a signature failing (nothing saved), which the fake never does.

**Depends on:** WP-UI-14, part 2 (`wp/WP-UI-14-rule-editor`). **Reviewer:** R3. **Size:** one branch, planned at about 380 changed lines.

### WP-UI-14, part 4: the approver's signature

**Built** on `wp/WP-UI-14-approve`, with no pull request ([log](../log/2026/12/2026-12-07-wp-wp-ui-14-approve.md)), stacked on WP-UI-14, part 3; the owner asked for no pull requests for now (2026-11-30). The last part of Pack Studio v1.

**Goal:** a Pack Approver adds the signature that makes a version installable (web-screens.md, `/studio/[packId]/sign`: "for the approver, the same fail-closed pattern as the sign-off panel (proposed: the typed word `approve`)"; `/studio`: "Pack Approver sees drafts waiting for a signature").

**Interface:**

- `StudioHome` gains whether the person holds Pack Approver, and the versions waiting for an approver's signature (pack, version, its author and its ledger entry). `approveVersion(packId, version)` adds the approver's signature and gives its ledger entry; it's refused without Pack Approver, from the version's own author, or for a version not waiting.
- `/studio`, for a Pack Approver: "Waiting for an approver's signature", each version with Approve, opening a dialog that names its author and releases only on the typed word `approve`. The entry written, or the refusal's reason, shows in the dialog; an approved version leaves the list.
- The fake writes the approver's signature as `pack.sign` with the role `approver` (proposed, as in part 3).

**Acceptance tests:**

- Vitest: a version signed by its author waits for an approver; its author's approval is refused, someone without the role is refused, and a second person with Pack Approver approves it, adding their name to its signers; the home lists the waiting versions for an approver, the dialog releases only on `approve`, and shows a refusal.
- Playwright (`e2e/studio.spec.ts`): after signing 1.1.0, the home shows it waiting, and its author's approval is refused, saying why. (A second person's approval is in the unit tests; the demo signs in a second person as one of its own people, [the pitch demo, part 2](#the-pitch-demo-part-2-the-second-person-signs-in).)

**Ledger:** `pack.sign` with the role `approver` (proposed). **Neutrality:** no sector terms.

**Files:** `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `src/routes/studio/` (`+page.svelte`, `studio.test.ts`), `src/lib/ui/components/` (an approve dialog and its test) and `e2e/studio.spec.ts`, all under `apps/web/`.

**Docs:** this page, the [web data contract](web-data-contract.md), [web screens](web-screens.md), the [design system](design-system.md), `state.md` and a work-log entry.

**Out of scope:** installing or upgrading to the approved version (`/packs/install`, later); a second person signing in within the demo (the pitch demo, step 15).

**Depends on:** WP-UI-14, part 3 (`wp/WP-UI-14-sign`). **Reviewer:** R3. **Size:** one branch, planned at about 360 changed lines.

### The pitch demo, part 1: steps 2 to 6 against the fake

**Built** on `wp/ADR-0035-pitch-demo`, with no pull request ([log](../log/2026/12/2026-12-07-wp-adr-0035-pitch-demo.md)), stacked on WP-UI-14, part 4; the owner asked for no pull requests for now (2026-11-30). Step 15 of the build order; ADR-0035 §13: "The pitch demo script is a browser test". Step 14 waits: classification and skills were deferred by the owner, and the notices page needs a decision on where its list comes from.

**Goal:** the pitch demo's six steps (web-screens.md, "the pitch demo") as one browser test against the demo build, each step through the screens it shows.

**Interface:**

- `e2e/pitch-demo.spec.ts` gains steps 2 to 6:
  - 2: the evidence read into boxes, verdicts with their clauses and a calculation on the assessment, and a run the Challenger sends back once, replanned, then approved at the gate;
  - 3: the second sector pack activated and made the working pack, the shell taking its word, and the run's starter told a second person must approve;
  - 4: an authority rule routing an approval to the Approver;
  - 5: the stored run's release verified, unchanged, and its evidence pack exported from the receipt (the QR code waited for the owner; since [part 4](#wp-ui-03-part-4-the-qr-codes) the step opens the page from the receipt's link);
  - 6: in Pack Studio a limit changes, the pack's tests run, and the new version is signed into the ledger.
- No screen changes.

**Acceptance tests:** the pitch demo's six steps pass on desktop and tablet against the demo build.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `e2e/pitch-demo.spec.ts`, under `apps/web/`.

**Docs:** this page, [web screens](web-screens.md) (the demo steps), `state.md` and a work-log entry.

**Out of scope:** the Playwright snapshots in light, dark, reduced motion, Hindi and print (ADR-0035 §13), which need baselines for each platform CI runs on, and so a decision on how they're made; running the demo against the real server (step 15's second half), which waits for the server's screens; a second person signing in within the demo ([part 2](#the-pitch-demo-part-2-the-second-person-signs-in)).

**Depends on:** WP-UI-14, part 4 (`wp/WP-UI-14-approve`). **Reviewer:** R3. **Size:** one branch, planned at about 200 changed lines.

### Fix: Pack Studio's test results, empty limits and the way back

**Built** on `fix/WP-UI-14-studio-polish`, with no pull request ([log](../log/2026/12/2026-12-08-fix-wp-ui-14-studio-polish.md)), stacked on the pitch demo, part 1. Found by looking at Pack Studio's screens while checking the pitch demo.

**Problem:** in the tests panels, a passing test whose expected verdict is Fail showed a red "Fail" mark followed by "Passes", which read as a contradiction. A rule with no written limits left its cell empty. After signing, the sign page's "Back to the draft" led to a draft that had just closed.

**Fix:** each test's result reads with the outcome first, "Passes: expected Fail, got" and the verdict mark, the same for a failing one. An empty limit shows the dash the rest of the app uses. Once a version is signed, the sign page links back to Pack Studio.

**Tests:** the workspace's, the rule editor's and the sign page's unit tests, and `e2e/studio.spec.ts`, each failing before the change.

### WP-UI-16, part 1: the notices list, from the build

**Built** on `wp/WP-UI-16-notices`, with no pull request ([log](../log/2026/12/2026-12-08-wp-wp-ui-16-notices.md)), stacked on the Pack Studio fix; the owner asked for no pull requests for now (2026-11-30). Step 14's notices; the owner chose on 2026-12-08 to build the list from the app's own build files rather than wait for the server. Classification and skills stay deferred. Part 2 is the page.

**Goal:** one list of every bundled component, with its version, licence, how it's used and where its source is (web-screens.md, `/admin/notices`; §2.7), made by the build from what it ships.

**Interface:**

- `tools/notices/notices.mjs` gives the build's list as well as its text: the packages the build ships (as for `THIRD-PARTY-NOTICES.txt`, now each with where its source is, an https address from its manifest's repository or homepage), and the bundled services under `deploy/third-party/` (each one's name and version and image from `VERSION`, its source from `SOURCE`, and its `NOTICE` and `LICENSE` texts). Each copy the build ships counts, so two versions of one package each have their notice (the app's `marked` 18.1.1 and the 17.0.6 inside `@tiptap/markdown`; before, only one was listed). A build with no packages or no services fails rather than ship an empty page.
- The build writes that list as `third-party-notices.json` beside `THIRD-PARTY-NOTICES.txt`; the dev server, which has no bundle, serves the same path from the app's direct dependencies and the services.
- `Notice` in `types.ts`: a component's name, version, licence (a package's SPDX licence; a service's is in its notice), how it's used (imported, or a separate, unmodified service), its source, and its licence and notice text. `listNotices(fetch?)` reads the list from the app's origin and refuses one that isn't shaped as a notices list, saying so.

**Acceptance tests:**

- Vitest (`tools/notices/notices.test.mjs`): a package's source from its manifest; the list, each package once and sorted; the services read from their four files.
- Vitest (`fake.test.ts`): the notices read from the app's origin, and a malformed list refused.

**Ledger:** nothing. **Neutrality:** no sector terms.

**Files:** `tools/notices/` (`notices.mjs`, `notices.test.mjs`), `apps/web/vite.config.ts`, `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`).

**Docs:** this page, the [web data contract](web-data-contract.md), `state.md` and a work-log entry.

**Out of scope:** the page (part 2); a machine-readable licence for the bundled services, which `deploy/third-party/` doesn't hold (their notices name it in prose); the Python packages' SBOM, which the server's notices cover.

**Depends on:** the Pack Studio fix (`fix/WP-UI-14-studio-polish`). **Reviewer:** R3. **Size:** one branch, planned at about 280 changed lines.

### WP-UI-16, part 2: the notices page

**Built** on `wp/WP-UI-16-notices-page`, with no pull request ([log](../log/2026/12/2026-12-08-wp-wp-ui-16-notices-page.md)), stacked on part 1; the owner asked for no pull requests for now (2026-11-30). Step 14's notices are built; classification and skills stay deferred.

**Goal:** the third-party notices page (web-screens.md, `/admin/notices`): every bundled component with its version, licence, how it's used and where its source is, each row opening to its licence and notice text (§2.7).

**Interface:**

- `/admin/notices` (`+page.ts`, `+page.svelte`): the load hands the page `listNotices`' promise, so the page shows skeleton rows while the list loads, and the source's refusal if it doesn't load or isn't shaped as notices.
- A compact table: component, version, licence (a service's reads "In its notice"), how it's used ("Imported", or "Separate service, unmodified"), and the source as a link that leaves 4CE. Cells wrap at spaces, hyphens and the slashes in a name or address, never inside a word, and a name or licence stays whole between them, so the table fits the admin frame from a tablet up. Each row opens to a service's image and the text in Plex Mono.
- A Notices link in the admin strip. The admin area's guard stays as it is, admins only, while web-screens.md's open question on who may read the notices is unsettled.

**Acceptance tests:**

- Vitest (`routes/admin/notices/notices.test.ts`): a package's and a service's columns, with the source as a link; a row opening to its text, and a service's to its image; skeleton rows while the list loads; the refusal shown when it doesn't.
- Playwright (`e2e/notices.spec.ts`): an admin opens Notices from the admin strip, finds a bundled service and a package, and opens a row to its licence text.

**Ledger:** nothing. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/admin/` (`+layout.svelte`, `notices/` with `+page.ts`, `+page.svelte` and `notices.test.ts`), `apps/web/e2e/notices.spec.ts`.

**Docs:** this page, web-screens.md's built-so-far line, `state.md` and a work-log entry.

**Out of scope:** reading the notices without Admin (the open question); the Python packages' notices, which the server's own will cover; search and sorting, as the list changes only with a release.

**Depends on:** part 1. **Reviewer:** R3. **Size:** one branch, planned at about 250 changed lines.

### The pitch demo, part 2: the second person signs in

**Built** on `wp/ADR-0035-pitch-demo-second-person`, with no pull request ([log](../log/2026/12/2026-12-08-wp-adr-0035-pitch-demo-second-person.md)), stacked on WP-UI-16, part 2; the owner asked for no pull requests for now (2026-11-30). Step 15 of the build order. The owner chose on 2026-12-08 that the demo signs in as its own people, option A of [two](../log/2026/12/2026-12-08-wp-wp-ui-16-notices.md#a-second-person-in-the-demo-two-options), with no demo-only controls.

**Goal:** the pitch demo's step 3 goes on past the starter's refusal: the starter signs out, a second person signs in on the sign-in page, finds the work in their approval queue and approves it.

**Interface:**

- The fake's sign-in (`src/lib/data/fake.ts`): an email that belongs to one of the demo's people (Asha Rao, the 4CE Administrator, or anyone added on People) signs in as that person, with their id, name and role, so the access roles kept by id come too; a locked person is refused, as the Lock dialog says. Whoever signs out keeps their account. Only an email the demo doesn't know makes a new person, named from the part before the @, as before. Sign-up refuses an email that already has an account, as adding a person does.
- `e2e/pitch-demo.spec.ts`, step 3: the 4CE Administrator made a Reviewer on the access roles screen; after the starter's refusal, Sign Out and the 4CE Administrator signing in on the sign-in page; the work waiting under "For me to decide"; their approval releasing it.
- No screen changes.

**Acceptance tests:**

- Vitest (`source.test.ts`, `fake.test.ts`): a known email, in any case and with spaces, signs in as that person with their access roles; whoever signed out signs in again as themselves; a locked person is refused until unlocked; an unknown email makes one new person, the same one the next time; sign-up refuses a taken email; the run's starter, signing in again, is still refused, and the second person's approval releases the run.
- Playwright: the pitch demo's step 3 as above, on desktop and tablet, ending "Released by 4CE Administrator".

**Ledger:** nothing new; the access roles change writes its `config.change` entry, as before. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`fake.ts`, `fake.test.ts`, `source.test.ts`), `apps/web/e2e/pitch-demo.spec.ts`.

**Docs:** this page, the [web data contract](web-data-contract.md) (the demo build's sign-in), [web screens](web-screens.md) (the demo steps), `state.md` and a work-log entry.

**Out of scope:** a Reviewer among the demo's people from the start; a second person in Pack Studio's browser test, which its unit tests cover; checking passwords, which the fake still drops unread.

**Depends on:** WP-UI-16, part 2 (`wp/WP-UI-16-notices-page`). **Reviewer:** R3. **Size:** one branch, planned at about 250 changed lines.

### Fix: the approval queue names each run's pack

**Built** on `fix/WP-UI-10-approval-queue-pack`, with no pull request ([log](../log/2026/12/2026-12-09-fix-wp-ui-10-approval-queue-pack.md)), stacked on the pitch demo, part 2. Seen while checking it; the owner asked for the fix (2026-12-09).

**Problem:** the approval queue's Pack column named Core@1.0.0 for every run, so the work asked under Batch checks in the pitch demo's step 3 read Core@1.0.0. The fake's queue always named the core pack.

**Fix:** the fake keeps the working pack's name and version on a run when its question is asked, and the queue names that pack, after the working pack changes too. The [data contract](web-data-contract.md) now says the pack is the one the run was asked under.

**Tests:** `fake.test.ts`, one run asked under Core and one under Batch checks, read after switching back to Core; the pitch demo's step 3, the waiting work reading Batch checks@0.3.0. Each failed before the fix.

**Not changed here:** a run's receipt, and so its details panel's Receipt tab and its evidence pack, still named Core 1.0.0 whichever pack it was asked under; [the follow-ups' fix](#fix-each-runs-own-pack-and-pack-studios-second-person) changed that.

### Fix: each run's own pack, and Pack Studio's second person

**Built** on `fix/WP-UI-10-follow-ups`, with no pull request ([log](../log/2026/12/2026-12-09-fix-wp-ui-10-follow-ups.md)), stacked on the approval queue's fix. The three follow-ups it left; the owner asked for all three (2026-12-09).

**Problem:**

- A run's receipt named Core 1.0.0 whichever pack it was asked under: every scripted run closed with the stored run's receipt. So did the details panel's Receipt tab and the evidence pack's rule pack.
- "Who decides" in the approval queue, and the sign-off panel's "Who approves", named the gate role in the working pack's words: with Core working again, a run asked under Batch checks read Reviewer, not Release reviewer.
- Pack Studio's browser test stopped at its author's refusal; a second person's approval was left to its unit tests.

**Fix:**

- The fake keeps the whole working pack on a run when its question is asked, and the run closes with that pack's name, version and hash in its receipt, and so in its evidence pack.
- A run's pack (`RunPack`: name, version, and its names for the roles it renames) is on the queue's `Approval` and on the sign-off request's `Gate`. `roleName` names a role in that pack's words; with no run's pack, in the working pack's, as before.
- Pack Studio's browser test goes on: the 4CE Administrator is made a Pack Approver, signs in and approves Core 1.1.0, and the approval's ledger entry shows.

**Tests:** `fake.test.ts`, the receipt and the evidence pack of a run asked under Batch checks and decided with Core working, and the queue's and the gate's run pack with its role names; `approvals.test.ts` and `signoff.test.ts`, the gate role in the run's own pack's words whatever the working pack; the pitch demo's step 3, the released run's Receipt tab reading Batch checks 0.3.0. Each failed before the fix. Pack Studio's browser test changed only the test, so it had nothing to fail on first.

**Not changed:** the stored chats' runs, and their assessments, were asked under Core and still name it. The fake routes every gate to the reviewer role, so a pack's other role names don't show there. [The stand-in data's fix](#fix-the-stand-in-datas-assessments-and-higher-role) changed both.

### WP-UI-11, part 2: the verification page signed out

**Built** on `wp/WP-UI-11-verify-signed-out`, with no pull request ([log](../log/2026/12/2026-12-10-wp-wp-ui-11-verify-signed-out.md)), from `4ce-core` at `d32219fb`. The owner took it off hold on 2026-12-10; the QR codes that will open it still wait for the owner's yes to a package.

**Goal:** a QR code on a deliverable is scanned by whoever holds it, so `/verify/[fingerprint]` opens without signing in, showing what the spec's open question 4 proposes: the result, the fingerprint, the ledger position, the release time and the chain status, with the run, its subject and its approver after signing in.

**Interface:**

- `Verification.releasedAt`: when it was released, for anyone who checks. `release` (run, subject, approver) stays for a signed-in person and no longer carries the time.
- The sign-in guard (`routes/+layout.ts`) lets `/verify/[fingerprint]` through signed out, and the root layout then draws it outside the app shell, as it does the sign-in page.
- Signed out, the page has its own top bar (the logomark and "Verification", without the egress pill, which opens a signed-in page); the ledger entry is named but not linked, as the ledger needs signing in; and a released fingerprint offers "Sign in to see the run, its subject and who approved it". Signed in, it is as before, in the app shell.
- The server will leave the names out for someone signed out. A dev build's fake doesn't share the server's session, so the page's loader leaves them out too.

**Acceptance tests:**

- Vitest: the fake still says when it was released for someone signed out; the page, signed out, shows the result, the entry unlinked, the chain and the release time, offers sign-in, and shows neither the approver nor the egress pill; signed in, the entry links to the ledger and the details show.
- Playwright (`e2e/verify-signed-out.spec.ts`, in the `server` project: the dev build with a throwaway 4CE server, where nobody starts signed in): the stored run's fingerprint at 1042 shows released and unchanged, with its entry, chain and release time, without the run, the approver or the app shell; after signing in from its link, the page shows the run and the approver.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `src/routes/+layout.ts` and `+layout.svelte`, `src/routes/verify/[fingerprint]/` (`+page.ts`, `+page.svelte` and its test), `src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `e2e/verify-signed-out.spec.ts` and `playwright.config.ts`, all under `apps/web/`.

**Out of scope:** the QR codes; coming back to the page after signing in (sign-in lands on a new chat, as it always has); whether a signed-in person may see the details, which the server will decide by access; the loading state.

**Reviewer:** R3.

### Fix: the stand-in data's assessments and higher role

**Built** on `fix/WP-UI-10-stand-in-gaps`, with no pull request ([log](../log/2026/12/2026-12-11-fix-wp-ui-10-stand-in-gaps.md)), stacked on WP-UI-11, part 2. The two gaps [the follow-ups' fix](#fix-each-runs-own-pack-and-pack-studios-second-person) left; the owner asked for both and chose how the higher role works (2026-12-10).

**Problem:**

- Only the stored run had an assessment, so a live run's said no rules applied, though its Analyst had compared the reading with the limit, and nothing showed the pack a live run was asked under.
- The fake routed every gate to the reviewer role and refused every release under an authority result, so nobody could release a run an authority rule had routed to a higher role.

**Fix:**

- Every run has an assessment once its Analyst is done: the stored run's verdicts and calculations, as every run reads what the stored run read, under the pack it was asked under (name, version and hash), with its gate's authority result when it has one. A run whose Analyst failed has none.
- The higher role, as the owner chose: an authority result's role names one of the pack's own roles, whose core role says who may approve, and the stand-in packs give their Approver to Admins. So the gate's role is Admin: the queue's "Who decides" reads Admin and the run is an Admin's to decide, and `decide` refuses anyone else, saying "This needs a higher role: Approver." Withholding and returning stay open to anyone, as before.
- The sign-off panel can't see the person's access roles, so under an authority result it names the higher role with the core role behind it, "This needs a higher role: Approver (Admin).", with the rule that routed it, and leaves Approve to the data source's check. Under maker-checker the run's starter is still told someone else must approve, with Approve disabled.

**Tests:** `fake.test.ts`: every run's assessment once its Analyst is done, under its own pack, with the authority result only when its gate has one; the batch size question's gate going to Admin, an Admin's to decide and release; someone without Admin refused, who may still withhold. `signoff.test.ts`: the authority line with its core role, Approve left to the data source; with maker-checker too, the starter told someone else must approve. The pitch demo's step 3, the Batch checks run's assessment reading Batch checks@0.3.0, and step 4, the demo's Admin releasing the batch size run; `approvals.spec.ts`, that run an Admin's to decide. Each failed before the fix, except the refusal, which held before and after.

**Not changed:** packs don't list their own roles in the data contract, so the Approver's core role is the fake's stand-in; whether a rule pack's `approver_role` names a pack role, and how, is open for R1. The demo's person, Asha Rao, holds Admin and Core has no maker-checker, so she may release the batch size run she asked. At a Reviewer's gate the fake still checks no role, as before.

**Reviewer:** R3.

### Fix: the sign-in form's first field took focus late

**Built** on `fix/WP-UI-06-sign-in-focus`, with no pull request ([log](../log/2026/12/2026-12-11-fix-wp-ui-06-sign-in-focus.md)), stacked on [the stand-in data's fix](#fix-the-stand-in-datas-assessments-and-higher-role). The owner asked for the cause of CI's one macOS failure on `d32219fb` to be found and fixed in this batch (2026-12-10).

**Problem:** Pack Studio's browser test failed once, on macOS on the tablet project: after Asha signed out, the 4CE Administrator's sign-in never reached the app. The sign-in form focuses its email field on the first frame after it appears, and the route's crossfade, a view transition, holds frames back while it swaps the page. On a slow machine that frame can come after the person, or a browser test, has gone on to the password field: the email field takes the focus back, the password is typed into it, and Sign in finds no password.

**Fix:** the first field takes focus only if focus is still where it was when the field appeared, or on the page itself, where SvelteKit puts it after a route change (`AuthField`). Switching the card to a new account still focuses the name field, though Chrome leaves focus on the switch button.

**Tests:** `sign-in.test.ts`: the email field focuses on the first frame, but not over the password field the person went to first, failed before the fix and passes after; switching to a new account focuses the name field, passing before and after, so the fix can't stop it. In the browser, with a throwaway spec: holding the sign-in page's first frame back until the password field had focus failed 6 of 6 before the fix, as CI did, and passed 6 of 6 after. Unforced, with the CPU slowed and 6 workers, CI's flow failed 3 of 80 before the fix; after it, 160 of 160 passed (80 each).

**Not changed:** Pack Studio's browser test and its timeouts, which waited correctly; the crossfade itself.

**Reviewer:** R3.

### WP-UI-03, part 4: the QR codes

**Built** on `wp/WP-UI-03-qr-code`, with no pull request ([log](../log/2026/12/2026-12-11-wp-wp-ui-03-qr-code.md)), stacked on [the sign-in focus fix](#fix-the-sign-in-forms-first-field-took-focus-late). The owner approved the package, uqr 0.1.3 (MIT), on 2026-12-10.

**What it does:** a record with a ledger entry carries a QR code for the verification page at that entry, `/verify/<fingerprint>?at=<entry>`, as a full address a phone can open. On the receipt it sits under the ledger entry with a link to the same page; on the audit sheet, at the end of the footer, after the print time and the ledger position. No ledger entry, no code.

**How:** `QrCode` draws uqr's grid (error correction M, a quiet zone of four modules) as one SVG path of dark modules on a white ground, in the primitive white and black, so it reads the same in both themes and in print; nothing is inserted as markup. The address is the page's own origin and base path (`appHref`).

**Tests:** `qr-code.test.ts`: every dark module, the quiet zone, one image with its name. `signoff.test.ts`: the receipt's code and link, and none before a ledger entry. `audit.test.ts`: the footer's code. Both compare the drawn code with the code for the expected address. The pitch demo's step 5 starts from the receipt: the code shows, and its link opens the verification page.

**Not changed:** the verification page; the deliverable files.

**Reviewer:** R3.

### The pitch demo, part 3: the snapshots

**Built** on `wp/ADR-0035-pitch-demo-snapshots`, with no pull request of its own ([log](../log/2026/12/2026-12-16-wp-adr-0035-pitch-demo-snapshots.md)), stacked on [WP-UI-03, part 4](#wp-ui-03-part-4-the-qr-codes). The owner chose a set of its own, with macOS's images and kept out of `just check`, on 2026-12-10, and to store the images through Git LFS on 2026-12-15.

**Goal:** reference images of the pitch demo's screens in light, dark, reduced motion, Hindi and print (ADR-0035 §13), so a change that alters how a demo screen looks fails a comparison until someone looks at it.

**Interface:**

- `npm run e2e:snapshots` (`playwright.snapshots.config.ts`, `snapshots/pitch-demo.spec.ts`): a screen for each of the six steps (the Sovereignty page; the stored run's assessment; Packs; the review before release that asks for a higher role, after step 4's question; the verification page; Pack Studio, reached as step 6 reaches it) and the audit sheet, each in the five modes: 35 images. The window is 1440 px wide and grows until nothing in it scrolls, as the app scrolls inside its own frame, so each image holds the whole screen. It runs on a demo build of its own on port 4313, never a server already running, at a fixed moment (2026-12-10, 10:00 in Asia/Kolkata, the browser's time zone, with `en-IN` as its locale), and waits for each screen's content before the picture.
- The images are `snapshots/images/<screen>-<mode>-desktop-darwin.png`, stored through Git LFS, as `.gitattributes` already sends every PNG there. The folder is set in the config, as Playwright's own (`pitch-demo.spec.ts-snapshots`) isn't kebab-case and fails the repo check.
- After a change meant to show, `npm run e2e:snapshots -- --update-snapshots` makes them again; every changed image is looked at before it's committed.
- What the images found: in the dark theme the audit sheet's parts took the dark colours, on screen and when printed from the dark theme, and its logo, sign-off step and glyph went white on white. The sheet now takes paper's colour roles on screen, as print gives the whole page, with the light theme's prose ink (`--prose-light`, which `theme.css` names once for both); and `Logomark`, `StageRail` and `NodeGlyph` take `paper` (set on the sheet), which keeps their light look in either theme and in print.

**Acceptance tests:** a second run matches every image. With the audit sheet's fix and the old images, the four on-screen audit images fail and the printed one passes.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/playwright.snapshots.config.ts`, `apps/web/snapshots/`, `apps/web/package.json` (the script), `apps/web/svelte.config.js` (type checking), `apps/web/README.md`; for the audit sheet, `src/routes/runs/[runId]/audit/+page.svelte`, `src/lib/ui/components/` (`Logomark`, `StageRail`, `NodeGlyph`) and `src/lib/ui/tokens/theme.css`, under `apps/web/`.

**Docs:** this page, [web screens](web-screens.md) (the pitch demo), the [design system](design-system.md#checks) (Checks), the web README, `state.md` and a work-log entry.

**Out of scope:** Linux's and Windows's images, which need a CI job a person adds, whose checkout turns on `lfs: true`; the tablet width; an image of the sheet printed from the dark theme; `/ui`'s snapshots (ADR-0035 §13), a named follow-up.

**Reviewer:** R3.

### WP-UI-09, part 1: collections and their ingest on the fake

**Built** on `wp/WP-UI-09-collections-data`, with no pull request ([log](../log/2026/12/2026-12-18-wp-wp-ui-09-collections-data.md)), off `4ce-core` at `3536a078`. Step 9 of the build order, Knowledge. The owner approved the plan on 2026-12-18 ("Yes to all"): `/knowledge` replaces the workspace's knowledge, and Knowledge stays in M1. Part 2 is the collections page, part 3 a collection's page, part 4 its uploads, and part 5 removes the workspace's knowledge.

**Goal:** the data the knowledge screens read (web-screens.md, `/knowledge` and `/knowledge/[collectionId]`), on the fake until the server's ingest (WP-KN-01 to WP-KN-03) serves it.

**Interface:**

- In `types.ts`: `Collection`, `CollectionList`, `IngestState`, `CollectionDocument`, `UploadLimits`, `CollectionView` and `Upload`. The calls are `listCollections`, `watchCollections`, `createCollection`, `watchCollection` and `uploadDocument` ([web data contract](web-data-contract.md#collections)).
- The fake holds two stand-in collections: the batch reports the stored run cites, and the plant notes. Everyone reads them (row-level security is M2); an Admin or a collection's owner creates collections and uploads.
- An upload outside the limits is refused, as is one from a person who may not upload. The limits are PDF, DOCX, XLSX, PPTX, TXT, MD and CSV files up to 50 MB, stand-ins until the server sets them.
- An upload within them is hashed with SHA-256 and stored with `file.write`, as the file store writes it. It then moves through ingest on the fake's clock, one change at a time: scanning, which flags the EICAR test file's marker; parsing, where a binary kind must start with its format's header and a text kind must hold some text; then indexed.
- The same content again in the same collection comes back as the document holding it.
- Watching gives the view now, then again after each change, so a page shows each state as it comes.

**Acceptance tests:** Vitest (`fake.test.ts`), eight tests:

- the stand-ins with their counts;
- creating a collection, and a blank name refused;
- only an Admin or an owner creating or uploading;
- an upload's four states one at a time, counted once indexed, with its `file.write`;
- the same content recognised;
- a type and a size refused;
- the scan's flag, an unreadable PDF and an empty text file, each failing with its reason;
- a missing collection, watched as nothing.

**Ledger:** `file.write` for each stored file. Creating a collection writes nothing on the fake: its entry type is WP-KN-01's to name. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`).

**Docs:** this page, the web data contract and a work-log entry.

**Out of scope:**

- the screens (parts 2 and 3);
- classification and row-level security (M2, WP-UI-17);
- deleting or re-reading a document;
- a document's own page (later, WP-UI-25).

**Depends on:** `4ce-core` at `3536a078`. **Reviewer:** R3. **Size:** one branch, about 600 changed lines with its tests and docs.

### WP-UI-09, part 2: the collections page

**Built** on `wp/WP-UI-09-collections-page`, with no pull request ([log](../log/2026/12/2026-12-19-wp-wp-ui-09-collections-page.md)), stacked on [part 1](#wp-ui-09-part-1-collections-and-their-ingest-on-the-fake). The owner settled web-screens.md's open question 9 on 2026-12-18: Knowledge stays in M1.

**Goal:** the document collections a person may read, so they know what answers can draw on (web-screens.md, `/knowledge`).

**Interface:**

- `/knowledge` (`+page.svelte`): the page watches `watchCollections`, so it draws at once with skeleton rows, shows the list when it comes, keeps it live while ingest runs, and shows the source's refusal if it doesn't load.
- A table at default density: each collection's name with the `database` glyph, its documents (with those still in ingest after the count), its last ingest as an age ("Not yet" before any), and its owner. Classification is M2.
- New collection, for an Admin or a collection's owner: a small dialog of a name and a description. A refused name shows on its field; any other refusal under the fields. The list takes the new collection from the watch.
- With no collections, the empty state, its one action New collection for those who may create one.
- The shell's Knowledge destination, after Approvals as web-screens.md lists the navigation, with the `database` glyph.

**Acceptance tests:**

- Vitest (`routes/knowledge/knowledge.test.ts`, six): the columns; the documents in ingest and a count changing live; New collection only for a person who may create one; the empty state's one action; creating from the dialog, with a refused name on its field; skeleton rows, then the refusal.
- Playwright (`e2e/knowledge.spec.ts`): the shell's Knowledge opens the collections, and a collection made from New collection joins the list first.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/knowledge/` (`+page.svelte`, `knowledge.test.ts`), `apps/web/src/lib/ui/components/AppShell.svelte`, `apps/web/e2e/knowledge.spec.ts`.

**Docs:** this page, web-screens.md (built so far, question 9 decided), the [design system](design-system.md) (the collections list, the `database` glyph) and a work-log entry.

**Out of scope:** opening a collection (part 3); classification (M2); sorting and filters, as a person reads only a few collections.

**Depends on:** part 1. **Reviewer:** R3. **Size:** one branch, about 450 changed lines with its tests, docs and log.

### WP-UI-09, part 3: a collection's page

**Built** on `wp/WP-UI-09-collection-page`, with no pull request ([log](../log/2026/12/2026-12-19-wp-wp-ui-09-collection-page.md)), stacked on [part 2](#wp-ui-09-part-2-the-collections-page).

**Goal:** one collection's documents, each followed through ingest until it can be cited (web-screens.md, `/knowledge/[collectionId]`), read-only until uploads come in part 4.

**Interface:**

- `/knowledge/[collectionId]` (`+page.svelte`): the page watches `watchCollection` for the id in its address, so it draws at once with skeleton rows, keeps each document's state live while ingest runs, and shows the source's refusal if it doesn't load. A collection the source doesn't have shows "Collection not found".
- The header: the name, the description, then the owner, the documents (with those still in ingest) and the last ingest as label and value. Back to Knowledge sits above it.
- A table at default density: each document's name, its kind as the file card's neutral type tag, its size and hash prefix as the file card writes them, its ingest state (a failed one in `stop` with the reason), when it was added and by whom. Classification is M2.
- With no documents, "No documents yet"; it says who may add them to a person who may not.
- On `/knowledge`, each collection's name opens it, and a collection made from New collection opens at once.

**Acceptance tests:**

- Vitest (`routes/knowledge/[collectionId]/collection.test.ts`, five): the header and a document's columns, with Back to Knowledge; a document followed from scanning to failed with its reason; no documents yet; a collection that doesn't exist; skeleton rows, then the refusal. In `knowledge.test.ts`, two more: each name links to its collection, and Create opens the new collection.
- Playwright (`e2e/knowledge.spec.ts`, two): the shell's Knowledge opens the collections and Batch reports opens from its name, with its indexed report; New collection opens the new collection, empty, and back on Knowledge it heads the list.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/knowledge/` (`+page.svelte`, `knowledge.test.ts`, and `[collectionId]/` with `+page.svelte` and `collection.test.ts`), `apps/web/e2e/knowledge.spec.ts`.

**Docs:** this page, web-screens.md (built so far for both pages) and a work-log entry.

**Out of scope:** uploading, the file cards and the empty state's Upload (part 4); classification (M2); a document's own page (later, WP-UI-25).

**Depends on:** part 2. **Reviewer:** R3. **Size:** one branch, about 510 changed lines with its tests, docs and log; the page's styles are a third of it.

### WP-UI-09, part 4: uploads and their file cards

**Built** on `wp/WP-UI-09-uploads`, with no pull request ([log](../log/2026/12/2026-12-19-wp-wp-ui-09-uploads.md)), stacked on [part 3](#wp-ui-09-part-3-a-collections-page).

**Goal:** a collection's owner or an Admin uploads documents and watches each one through ingest until it can be cited (web-screens.md, `/knowledge/[collectionId]`).

**Interface:**

- The upload area, for the collection's owner or an Admin: a dashed box that takes dropped files, with Upload opening the file picker (several files at once, of the kinds the source's limits allow), and what a collection takes, from those limits. With no documents, it holds the empty state, Upload its one action.
- Each file sent gets a file card, newest first, in a list that screen readers follow politely: Uploading…, then its document's state as the watch reports it (Scanning…, Reading…, Indexed), with the hash prefix once known. A refusal (kind, size, permission) or a failed ingest (the malware scan's flag, a file that can't be read) says why on its card. Content the collection already holds is recognised by its hash: "Already here as" the document that holds it.
- `FileCard` takes an optional note after the state, and leaves the hash out until it is known.

**Acceptance tests:**

- Vitest (`collection.test.ts`, five more): a dropped file's card followed to Indexed, with its hash prefix; a refusal on its card, and what a collection takes; a re-upload recognised; Upload only for the owner or an Admin; Upload as the empty state's one action, opening the picker. `file-card.test.ts`, one more: the note, and no hash until it is known.
- Playwright (`e2e/knowledge.spec.ts`, one more): a text file uploaded into Batch reports reaches Indexed on its card and in the table, and the same content again is "Already here as" it.

**Ledger:** nothing new; the fake writes a `file.write` entry for each document it keeps ([part 1](#wp-ui-09-part-1-collections-and-their-ingest-on-the-fake)). **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/knowledge/[collectionId]/` (`+page.svelte`, `collection.test.ts`), `apps/web/src/lib/ui/components/` (`FileCard.svelte`, `file-card.test.ts`), `apps/web/e2e/knowledge.spec.ts`.

**Docs:** this page, web-screens.md (built so far), the [design system](design-system.md) (the file card's note, the upload area) and a work-log entry.

**Out of scope:** progress within one large file (the fake takes a file at once); cancelling an upload; removing a document; classification (M2).

**Depends on:** part 3. **Reviewer:** R3. **Size:** one branch, about 410 changed lines with its tests, docs and log.

### WP-UI-09, part 5: the workspace loses its knowledge

**Built** on `wp/WP-UI-09-remove-workspace-knowledge`, with no pull request ([log](../log/2026/12/2026-12-19-wp-wp-ui-09-remove-workspace-knowledge.md)), stacked on [part 4](#wp-ui-09-part-4-uploads-and-their-file-cards). The owner's decision (2026-12-18): `/knowledge` replaces the workspace's knowledge, and the old addresses go there.

**Goal:** one place for knowledge. The workspace keeps Models, Prompts, Skills and Tools.

**Interface:**

- `/workspace/knowledge`, `/workspace/knowledge/create` and `/workspace/knowledge/[id]` redirect to `/knowledge`, before anything is read.
- The workspace's tab row has four tabs, and `workspaceCounts()` no longer counts knowledge bases.
- The model editor's Knowledge picker lists the collections (`listCollections()`) by name and description, and the admin access preview names them as the knowledge a person can reach.
- Removed: the knowledge base types (`KnowledgeBase`, `KnowledgeDocument`, `KnowledgeFolder`, `ContentQuery`) and their fourteen calls, from `listKnowledge` to `resetKnowledge`, with the fake's bases, folders and documents; the components only they used (`KnowledgeList`, `KnowledgeRow`, `KnowledgeDetail`, `ContentRow`, `CreateKnowledgeDialog`, `NewDirectoryDialog`, `TextComposer`, `AccessPanel`); and `lib/ui/knowledge.ts` down to `fileSize`, which the file card and a collection's documents table use.
- Kept: the groups' Knowledge permission switches, an admin setting for the server's knowledge.

**Acceptance tests:**

- Vitest: `workspace.test.ts` (four tabs with their counts) and `fake.test.ts` (the counts without knowledge bases; the model editor's data offers the collections; the access preview names them).
- Playwright (`e2e/knowledge.spec.ts`, two more): the three old addresses land on `/knowledge`; the model editor's Select Knowledge offers Batch reports and Plant notes.
- The tests of the removed code go with it: the three knowledge component suites, the fake's eight knowledge tests and the knowledge row text's three. What they tested no longer exists, so no check is weakened.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/workspace/` (`+layout.svelte`, `[tab]/`), `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `apps/web/src/lib/ui/` (`knowledge.ts`, `knowledge.test.ts`, `components/WorkspaceTabs.svelte`, `components/workspace.test.ts`, and the removed components and tests), `apps/web/e2e/knowledge.spec.ts`.

**Docs:** this page, the web data contract, web-screens.md (built so far), the design system (the file card's size) and a work-log entry.

**Out of scope:** the workspace's Skills tab (WP-SK-05 replaces it); the icons only the removed screens drew, which stay in the generated icon set.

**Depends on:** part 4. **Reviewer:** R3. **Size:** one branch, about 3,200 changed lines, nearly all of them removed code.

### WP-UI-06, part 2: the waiting page

**Built** on `wp/WP-UI-06-waiting-page`, with no pull request ([log](../log/2026/12/2026-12-25-wp-wp-ui-06-waiting-page.md)), stacked on `wp/WP-UI-06-accounts-base` (the accounts backend merged into the newest web branch). The owner of the backend stream built it at his direction (2026-12-25), for the frontend owner, Pranay (R3), to review. It is put under WP-UI-06 by inference: the rest of that package names the no-access pages. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** an account with no role yet gets no app. It sees that it waits for an Admin, can check again, and can sign out ([ADR-0048](../adr/0048-managing-accounts.md), point 6).

**Interface:** `/waiting`, a page outside the app shell in the backend-required page's look.

**Inputs and outputs:**

- The server source answers `role` `pending` for a person with no role, `admin` with the Admin role, and `user` with any other.
- A pending person on any route but `/auth`, `/error`, `/verify/[fingerprint]`, `/ui` and `/waiting` goes to `/waiting`, and no chat list is asked for. Anyone else on `/waiting` goes to `/`; someone signed out, to `/auth`.
- The routing reads the session from whichever data source the build uses. So in a demo build, a fake person given the role `pending` (Add user or Edit user) lands on `/waiting` too once signed in, where they got the whole app before.
- The verification page treats a pending person as signed out: outside the app shell, without the run, subject or approver.
- "Check again" reruns the root load, which opens the app once the account has a role. "Sign out" ends the session and goes to `/auth`; if it fails, the message shows as an error toast and the page stays.

**Acceptance tests:**

- Vitest: `server.test.ts` (no role is `pending`, any other role than Admin is `user`); `layout.test.ts` (where the root load sends a pending, approved and signed-out person, and that a pending one asks for no chats); `verify.test.ts` (a pending person sees what someone signed out sees).
- Playwright (`e2e/waiting.spec.ts`): a waiting account signs in and lands on `/waiting`, stays there across a reload and "Check again", gets the verification page outside the app shell, comes back from `/ledger`, and signs out.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`server.ts` and its test), `apps/web/src/routes/` (`+layout.ts`, `+layout.svelte`, `layout.test.ts`, `waiting/`, `verify/[fingerprint]/`), `apps/web/src/lib/i18n/messages/`, `apps/web/e2e/` (`account.ts`, `server.ts`, `waiting.spec.ts`) and `apps/web/playwright.config.ts`.

**Docs:** this page, web-screens.md (`/waiting`), the web data contract, api.md and a work-log entry.

**Out of scope:** approving an account in the web app (WP-UI-15, part 3); sign-up (part 4); noticing on its own that the account was approved.

**Depends on:** part 1 and WP-ID-02. **Reviewer:** R3. **Size:** one branch, about 340 changed lines.

### WP-UI-06, part 3: first-run setup on the server

**Built** on `wp/WP-UI-06-first-run`, with no pull request ([log](../log/2026/12/2026-12-25-wp-wp-ui-06-first-run.md)), stacked on `wp/WP-UI-06-first-run-e2e` (the empty server its browser tests need). The owner of the backend stream built it at his direction (2026-12-25), for the frontend owner, Pranay (R3), to review. It is put under WP-UI-06 by inference: first-run setup is how the first person gets to sign in. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** on a server with no account, the person holding its setup code makes the first account, an Admin, from the browser ([ADR-0048](../adr/0048-managing-accounts.md), point 1).

**Interface:**

- `createFirstAccount(name, email, password, code)`: the code is last, so the fake's two-argument version still fits.
- The sign-in card's first-account form asks for the setup code first, then the name, email and password, and says to enter the code the server printed when it started. That line takes a lighter grey in dark, where it was hard to read.
- `ServerError` is exported from `$lib/data`, so the page can tell `setup_done` from other refusals.

**Inputs and outputs:**

- `setupStatus()` sends `GET /api/setup` and answers `{ firstAccount }` from its `first_account` ([part 4](#wp-ui-06-part-4-sign-up-on-the-server) adds `signUp`).
- `createFirstAccount` sends `POST /api/setup` with `code`, `email`, `password` and `name`, and answers the person, an Admin, signed in. The code and the password go into that body only.
- A refusal about one field is a `FieldError` naming it: `setup_code_wrong` is the code's; `invalid_email` and `email_taken` the email's; `weak_password` the password's. `validation_failed` goes to the field its message starts with (`code: `, `name: `, `email: ` or `password: `), the display name's own message to the name, and anything else to the password. Every other refusal stays a `ServerError`.
- A blank code says "Enter the setup code." and nothing is sent.
- `setup_done` (someone else set the server up first) switches the page to sign-in, with the server's message still shown.
- When the server can't be asked whether it has an account, the page stays on sign-in, where submitting says why.
- A demo build doesn't change: the fake source has its account already.

**Acceptance tests:**

- Vitest: `server.test.ts` (the state is mapped; setup posts the four fields and keeps neither secret; each refusal's field; `setup_done` is a `ServerError`); `sign-in.test.ts` (the code field shows only in first-account mode, a blank one is named, the code is handed on, a `FieldError` marks its field); `auth-page.test.ts` (an unreachable server, `setup_done`).
- Playwright (`e2e/first-run.spec.ts`, on the empty server): a wrong code says so; the right one opens the app with the Admin Panel; signed out again, `/auth` shows sign-in.

**Ledger:** nothing new; the server records the account and a wrong code. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`types.ts`, `index.ts`, `server.ts` and its test, `source.test.ts`), `apps/web/src/lib/ui/components/` (`SignInForm.svelte` and `sign-in.test.ts`), `apps/web/src/routes/auth/` (the page and its test) and `apps/web/e2e/first-run.spec.ts`.

**Docs:** this page, the web data contract, web-screens.md, the design system, api.md and a work-log entry.

**Out of scope:** sign-up (part 4); the return path and session expiry (part 5); translating the sign-in card, whose words are English in every language. The setup code's label, message and line under the heading are literals like the rest of the card, not entries in `messages/{en,hi}.json`; translating the whole card, these included, is still to do.

**Depends on:** part 2, the first-run test set-up and WP-ID-02. **Reviewer:** R3. **Size:** one branch, about 500 changed lines with its tests, docs and log.

### WP-UI-06, part 4: sign-up on the server

**Built** on `wp/WP-UI-06-sign-up`, with no pull request ([log](../log/2026/12/2026-12-25-wp-wp-ui-06-sign-up.md)), stacked on `wp/WP-UI-06-first-run`. The owner of the backend stream built it at his direction (2026-12-25), for the frontend owner, Pranay (R3), to review. It is put under WP-UI-06 by inference: sign-up is the other way a person gets to sign in. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** on a server that takes sign-ups, a person asks for an account from the browser and waits for an Admin's approval ([ADR-0048](../adr/0048-managing-accounts.md), points 5 and 6).

**Interface:**

- `setupStatus()` answers `{ firstAccount, signUp }`; `signUp(name, email, password)` keeps its shape and now reaches the server.
- The sign-in page offers "Create an account" when `signUp` is true. The card's sign-up form already existed; the page never passed it the offer.

**Inputs and outputs:**

- `signUp` comes from `sign_up` in `GET /api/setup`: the server takes sign-ups (`FOURCE_SIGNUP`), the organisation's switch is on and the first account exists.
- `signUp` sends `POST /api/auth/signup` with `email`, `password` and `name` and the CSRF header, and answers the new person, `pending`, signed in, who lands on [`/waiting`](#wp-ui-06-part-2-the-waiting-page). The password goes into that body only.
- A refusal about one field is a `FieldError` naming it, by the same table as first-run setup ([part 3](#wp-ui-06-part-3-first-run-setup-on-the-server)): `email_taken` is the email's.
- `signup_closed` (sign-up turned off since the page asked) goes back to sign-in and withdraws the offer; `setup_needed` turns to the first-account form and marks the blank setup code. Both keep the server's message showing.
- Switching between sign-in and sign-up by the link clears the last message, which was about the other form.
- In dark, the link to the other form and the question before it take light inks, so both can be read.
- A demo build doesn't change: the fake source answers `signUp: false`.

**Acceptance tests:**

- Vitest: `server.test.ts` (`sign_up` is mapped; sign-up posts its three fields with the CSRF token and keeps no password; the answer is pending; `email_taken` marks the email; `signup_closed` is a `ServerError`); `auth-page.test.ts` (the link follows `signUp`; where each refusal about the whole form leaves the page); `sign-in.test.ts` (the link clears the last message).
- Playwright (`e2e/sign-up.spec.ts`): the link shows; a short password is refused on the password field; a new email signs up, lands on `/waiting` and signs out.

**Ledger:** nothing new; the server records the account and a refused sign-up. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`types.ts`, `server.ts`, `fake.ts` and tests; the comments in `source.ts` and `index.ts`), `apps/web/src/lib/ui/components/` (`SignInForm.svelte` and `sign-in.test.ts`), `apps/web/src/routes/auth/` (the page and its test), `apps/web/e2e/sign-up.spec.ts` and `apps/web/playwright.config.ts`.

**Docs:** this page, the web data contract, web-screens.md, the design system, api.md, `apps/web/README.md` and a work-log entry.

**Out of scope:** approving an account in the web app (WP-UI-15, part 3); the Admin's sign-up switch (WP-UI-15, part 4); the return path and session expiry (part 5); translating the sign-in card.

**Depends on:** part 3 and WP-ID-02. **Reviewer:** R3. **Size:** one branch, about 450 changed lines with its tests, docs and log.

### WP-UI-15, part 3: access roles and approval on the server

**Built** on `wp/WP-UI-15-access-on-server`, with no pull request ([log](../log/2026/12/2026-12-25-wp-wp-ui-15-access-on-server.md)), stacked on `wp/WP-UI-06-sign-up`, with the backend's `wp/WP-ID-02-role-change-entry` merged in. The owner of the backend stream built it at his direction (2026-12-25), for the frontend owner, Pranay (R3), to review. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** an Admin sees who holds which access role on the server, and lets a waiting account in by giving it one ([ADR-0048](../adr/0048-managing-accounts.md), points 6 and 9).

**Interface:**

- `serverAccess()` in `server.ts` gives `listAccess`, `setAccessRoles` and `setLocked`; a dev build takes all three from it.
- `setAccessRoles(id, roles)` answers `{ person, ledger? }`: no `ledger` when nothing was written.
- `ServerError` carries `role`, the role a `forbidden` refusal needs. Nothing shows it yet: the message names it.
- The Access roles tab names a person with no role "Waiting for approval".

**Inputs and outputs:**

- `listAccess` sends `GET /api/admin/users`. Each person's `name` is the display name, or the email when that is empty. The server's role names become `AccessRole`s, and a name the web doesn't know is dropped. `locked` is `is_active` false; a 15-minute lockout (`locked_until`) is not shown. There are no groups.
- `setAccessRoles` sends `PATCH /api/admin/users/{id}` with `roles` in the server's names and the CSRF header. `ledger` is the answer's `config.change` entry number, left out when that is `null`.
- `setLocked` sends nothing and is refused: "Locking an account isn't on the server yet."
- Save roles with the roles the person already has sends nothing and says nothing was recorded.
- A saved change names its ledger entry when there is one, and says only that the roles are saved when there is none.
- A refused list or change shows the server's message above the table. After a refused change the list is read again, so someone who is gone leaves it.
- A demo build keeps the fake source, which locks as before. The tab treats an unchanged save the same way there.

**Acceptance tests:**

- Vitest: `server.test.ts` (the eight names, an unknown one dropped, locked and last sign-in; the PATCH's path, body and CSRF header; the ledger number, and none for `null`; the refusals; `setLocked` sends nothing); `access-list.test.ts` (waiting for approval; an unchanged save; an outcome without a number; a refused load and change); `source.test.ts` (a dev build lists people from the server).
- Playwright (`e2e/approve.spec.ts`, against a real server): a new account signs up and waits; an Admin gives it Viewer on Access roles; its Check again opens the app.

**Ledger:** nothing new; the server records the change. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`types.ts`, `server.ts`, `source.ts` and tests; the comment in `index.ts`), `apps/web/src/lib/ui/components/` (`AccessList.svelte` and its test), `apps/web/e2e/approve.spec.ts` and `apps/web/playwright.config.ts`.

**Docs:** this page, the web data contract, web-screens.md, the design system, api.md, `apps/web/README.md` and a work-log entry.

**Out of scope:** People's Overview and Groups, which stay on stand-in data; locking, adding, editing and deleting a person, which have no endpoint; giving the stand-in person a role in a dev build, so Pack Studio's role checks there stay as the fake starts them; a session ending while the tab is open (WP-UI-06, part 5); translating the Access roles tab, whose words are English in every language. "Waiting for approval" and the message for an unchanged save are literals in `AccessList.svelte` like the rest of the tab, not entries in `messages/{en,hi}.json`; translating the whole tab, these included, is still to do.

**Depends on:** WP-UI-06, part 4 and WP-ID-02. **Reviewer:** R3. **Size:** one branch, about 500 changed lines with its tests, docs and log, over the planned 400.

### WP-UI-15, part 4: the sign-up switch

**Built** on `wp/WP-UI-15-sign-up-switch`, with no pull request, stacked on `wp/WP-UI-15-access-on-server`. The owner of the backend stream built it at his direction (2026-12-25), for the frontend owner, Pranay (R3), to review. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** an Admin turns sign-up on and off with the New Sign Ups switch in Settings, under Admin, Authentication, and it is the server's switch ([ADR-0048](../adr/0048-managing-accounts.md), point 5).

**Interface:**

- `serverAdminSettings(fake)` in `server.ts` gives `getAdminSettings` and `saveAdminSettings` over the fake source's two; a dev build takes both from it.
- The Authentication panel says so when the server's own setting keeps sign-up off: "Sign-up is off on this server (FOURCE_SIGNUP=off), whatever this switch says."
- An admin settings panel that can't be read or saved shows the server's message as an error toast.

**Inputs and outputs:**

- Reading the `authentication` panel sends `GET /api/admin/settings` and answers the stand-in values with `ENABLE_SIGNUP` (`signup` is `approval`) and `SERVER_SIGNUP` (`server_signup`) laid over them.
- Saving it sends `PATCH /api/admin/settings` with `signup`, `approval` or `off`, and the CSRF header, then keeps the panel's other values in the fake source, without `ENABLE_SIGNUP` or `SERVER_SIGNUP`. A refused change keeps nothing. Values that don't name the switch leave it as it is.
- Every other panel goes straight to the fake source, with no request.
- A demo build keeps the fake source, which never sets `SERVER_SIGNUP`, so it shows no note.
- The panel's Default User Role stays stand-in: on the server a new sign-up always waits for approval, whatever it says.

**Acceptance tests:**

- Vitest: `server.test.ts` (the panel merges `signup` and `server_signup`; another panel makes no request; a save sends the switch with the CSRF header and keeps the rest; a refused save keeps nothing); `source.test.ts` (a dev build reads the switch from the server); `admin-panel.test.ts` (the note follows `SERVER_SIGNUP`; a refused read and save toast).
- Playwright (`e2e/first-run.spec.ts`, against a real server): the first Admin turns New Sign Ups off and the sign-in page stops offering an account; on again, it offers one.

**Ledger:** nothing new; the server records a changed switch. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`server.ts`, `source.ts` and tests; the comment in `index.ts`), `apps/web/src/lib/ui/` (`admin-panels.ts`, `components/AdminPanel.svelte` and its test) and `apps/web/e2e/first-run.spec.ts`.

**Docs:** this page, the web data contract, the design system, api.md, `apps/web/README.md`, `state.md` and a work-log entry.

**Out of scope:** the panel's other values, which stay on stand-in data; importing an admin config, which doesn't change the server's switch; a session ending while the panel is open (WP-UI-06, part 5); translating the panel.

**Depends on:** WP-UI-15, part 3 and WP-ID-02. **Reviewer:** R3. **Size:** one branch, about 400 changed lines with its tests, docs and log.

### WP-UI-06, part 5: the session ending, with the return path

**Built** on `wp/WP-UI-06-session-end`, with no pull request, stacked on `wp/WP-UI-15-sign-up-switch`. The owner of the backend stream built it at his direction (2026-12-25), for the frontend owner, Pranay (R3), to review. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** a person whose session has ended (expired, signed out elsewhere, or a sign-in from before the server began ending old sessions) signs in again and lands back where they were. A screen whose person has changed under it (now waiting, or no longer an Admin) moves them off it.

**Interface:**

- `returnPath(value)` in `src/routes/auth/return-path.ts`: the address to open after signing in, from the sign-in address's `return` query.
- `sessionEvents`, exported from `$lib/data`: an `EventTarget` that dispatches `change` when the server refuses an admin call over the session.

**Inputs and outputs:**

- Someone signed out on a protected address goes to `/auth?return=` with that path and query, without the base path. `/` and `/waiting` are nowhere to come back to, so both lead to plain `/auth`.
- After signing in, signing up or first-run setup, the page opens `returnPath`'s answer. It follows only an address inside the app: another origin (however it is spelled), a path that begins `//`, the sign-in page itself (`/auth/` and `/%61uth` too), a value that doesn't parse or decode and no value all answer `/`.
- An admin call (the Access roles tab, the sign-up switch) refused with `not_authenticated`, `approval_pending` or `forbidden` dispatches `change` and then rejects as before, so the screen still shows the server's message. The session calls never dispatch it, or the reload's own question would start another.
- The root layout answers `change` by running its load again: an ended session goes to `/auth?return=`, a waiting account to `/waiting`, and someone no longer an Admin from an admin page to `/`.
- Nothing watches the clock: an ended session is noticed when the person opens a screen of another route (two chats, or two admin tabs, are one route), reloads the page or has an admin call refused.
- A demo build doesn't change but for the return path: the fake source never dispatches `change`.

**Acceptance tests:**

- Vitest: `return-path.test.ts` (an in-app path is kept; each way out of the app, and the sign-in page, answer `/`); `layout.test.ts` (where a signed-out visit is sent); `auth-page.test.ts` (signing in opens the return path); `server.test.ts` (which refusals dispatch `change`, and that the session calls' don't).
- Playwright, against a real server: `e2e/sign-in.spec.ts` (signed out on `/ledger`, signing in returns there); `e2e/session-end.spec.ts` (signed out in another tab, saving a role goes to sign-in, and signing in returns to the tab).

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`server.ts` and its test, `index.ts`), `apps/web/src/routes/` (`+layout.ts`, `+layout.svelte`, `layout.test.ts`, `auth/`), `apps/web/e2e/` (`sign-in.spec.ts`, `session-end.spec.ts`) and `apps/web/playwright.config.ts`.

**Docs:** this page, the web data contract, web-screens.md, api.md, an amendment to [ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md) and a work-log entry.

**Out of scope:** the session banner before a session expires; the no-access and error pages of WP-UI-06; a return path through the verification page's "Sign in" link; closing a settings dialog that is open on an admin panel when its person stops being an Admin on a screen they may still use.

**Depends on:** WP-UI-15, part 4 and WP-ID-02. **Reviewer:** R3. **Size:** one branch, about 400 changed lines with its tests, docs and log.

### WP-UI-09, part 6: the base models from the server

**Built** on `wp/WP-UI-09-models-on-server`, with no pull request, stacked on `wp/WP-UI-06-session-end`, with the model gateway's `wp/WP-MD-01-model-list` merged in. The owner of the backend stream built it at his direction (2026-12-26), for the frontend owner, Pranay (R3), to review. It doesn't wait for the generated client (WP-UI-05, part 2), because `server.ts` writes its shapes by hand ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md), point 5).

**Goal:** wherever a screen offers base models, a dev build offers the chat models of the configured [model server](models.md), not the stand-in's.

**Interface:**

- `serverModels()` in `server.ts` gives `listBaseModels`; a dev build takes it from the server.
- The screens that read it: the model editor's Base Model picker, Admin, Models, the task and arena model settings, the automation editor, the playground, the leaderboard (with the counts on Admin, Evaluations) and the usage page. Each takes it through `baseModelsFrom` (`src/lib/ui/base-models.ts`).

**Inputs and outputs:**

- `listBaseModels` sends `GET /api/models` ([the model list](api.md#the-model-list)) and answers each model as `{ id, name: id }`; the context length is shown nowhere.
- With no model server, or one that can't be used, the list is empty and the screens say none were found. A refusal rejects with the server's message, as other server calls do; it is not an admin call, so it dispatches no `change`. The screen shows the message as an error toast, once, and counts the list as empty, so the rest of it still loads.
- The list can take minutes to come while the model server loads, so no screen waits for it. The new-model page's picker says "Loading…" until it arrives. The leaderboard shows its rated models by their IDs, and says "Loading…" where none are rated. The Evaluations counts and Admin, Models' stored settings don't wait for it.
- A new automation starts on `4ce-tony` where that is listed, as in a demo build, and on the first listed model otherwise. A saved automation keeps its model.
- A demo build doesn't change.
- Still on stand-in data, beside the server's model names: the playground's answers, the access preview's models, the workspace's own models and the check that a new model's ID is free, and the usage and leaderboard rows, which show `4ce-tony` by its ID.

**Acceptance tests:**

- Vitest: `server.test.ts` (each model named by its ID; an unusable model server is an empty list; a refusal rejects); `source.test.ts` (a dev build takes the list from the server); `create-load.test.ts` (the new-model page's load doesn't wait for the list); `model-editor-view.test.ts` (the picker says the list is loading); `automations-view.test.ts` (a new automation takes the first listed model); `model-list-refused.test.ts` (each screen shows a refusal and loads the rest); `model-list-waiting.test.ts` (the leaderboard and Admin, Models don't wait for the list); `evaluations.test.ts` (the counts don't wait, and one refusal shows once); `create-page.test.ts` (the new-model page offers the listed models and shows a refusal).
- Playwright (`e2e/models.spec.ts`, against a real server with a stand-in model server that `e2e/server.ts` starts): the Base Model picker offers the chat model and not the embedding one.

**Ledger:** nothing new; reading the list writes no entry. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`server.ts`, `source.ts` and tests; the comment in `index.ts`), `apps/web/src/lib/ui/` (`base-models.ts`), `apps/web/src/lib/ui/components/` (the screens above and their view tests), `apps/web/src/routes/workspace/[tab]/create/`, `apps/web/src/routes/admin/evaluations/`, `apps/web/e2e/` (`server.ts`, `models.spec.ts`) and `apps/web/playwright.config.ts`.

**Docs:** this page, the web data contract, web-screens.md, the design system, api.md, `apps/web/README.md` and a work-log entry.

**Out of scope:** showing whether the model server is reachable, its kind or a context length; the Connections page, which stays stand-in; the chat composer's label, which names a role and not a model.

**Depends on:** the model gateway's model list (WP-MD-01) and WP-UI-06, part 5. **Reviewer:** R3. **Size:** one branch, about 600 changed lines with its tests and docs, after the merge.

### WP-UI-09, part 7: collections and uploads from the server

**Built** on `wp/WP-UI-09-collections-on-server`, with no pull request, stacked on [part 6](#wp-ui-09-part-6-the-base-models-from-the-server), with the upload branch of the server's ingest (`wp/WP-KN-01-upload`) merged in. The owner of the backend stream built it at his direction (2026-12-26), for the frontend owner, Pranay (R3), to review.

**Goal:** a dev build keeps real collections and real files: it lists, creates, views and uploads on the [server](knowledge.md).

**Interface:**

- `serverKnowledge()` in `server.ts` gives `listCollections`, `watchCollections`, `createCollection`, `watchCollection` and `uploadDocument`; a dev build takes all five from the server ([api.md](api.md#collections)).
- The server has no stream route, so a watch reads again every 2 seconds, gives only what changed, and stops when its signal aborts. A collection it doesn't have, or an address that isn't an id, is `undefined`, once. A read that fails ends the watch.
- A name already taken, or a name the server can't use, is a `FieldError` on `name`. An upload sends the file itself as the body; a type, size or permission refusal rejects with the server's message, which the file card shows.
- A collection call refused because the session ended or the account waits for approval dispatches `change`, as the admin calls do.
- `listCollections` takes a load function's `fetch`, as `currentUser` does; the model editor's load passes its own.
- The dev proxy (`vite.config.ts`) sends the server its own name as `Host`, so an `API_TARGET` behind TLS or name-based routing is reached. It keeps the answer to an upload the server refuses before reading it: it keeps the browser's `keep-alive` towards the server, and reads and drops the rest of the body. Without that, a file over the cap showed "Can't reach the 4CE server".
- `IngestState` gains `parsed`, labelled "Parsed": the server has read the document, and nothing indexes it yet.
- The demo build follows the server's two rules: every approved account may create a collection, and the list is by name.

**Known limit:** an account with no display name, such as one made by `create-user` without `--name`, shows a blank owner and a blank "Added by": the server sends the display name alone ([api.md](api.md#collections)), and the web makes none up. A fallback to the email belongs on the server, in a change of its own.

**Still stand-in:**

- ingest's progress and outcomes: nothing on the server reads an upload yet, so it stays "Scanning…" (part 8);
- `indexed` and citations (WP-KN-02 and WP-KN-03);
- classification (M2): the server stores `INTERNAL` and no screen sets it;
- the admin access preview's collections, saved models' knowledge, chat attachments, the Documents settings and the ledger screen, which have no endpoint yet. The model editor's Knowledge picker does show the server's collections, because it calls `listCollections`.

**Acceptance tests:**

- Vitest: `server.test.ts` (the list and a view mapped; the load's `fetch`; an unknown collection watched once; reading again every 2 seconds; creating, with a taken name on its field; uploading, a duplicate and the refusals; which refusals dispatch `change`); `source.test.ts` (a dev build asks the server, a demo build nothing); `collection.test.ts` (a parsed document); `fake.test.ts` (who may create, and the order). `create-load.test.ts` (the new-model page's load passes its own `fetch` for the collections); `dev-proxy.test.ts` (the proxy sends the server its own name as `Host`).
- Playwright (`e2e/knowledge-server.spec.ts`, against a real server): a new collection opens empty, and its name again is refused on the field; a text file is "Scanning…" and still there after a reload; the same content again is "Already here as" it; a kind and a size refused with the server's messages. On the demo build, `e2e/knowledge.spec.ts` now looks for a new collection where its name puts it.

**Ledger:** the server writes `knowledge.collection.create`, `file.write` and `knowledge.document.add` ([ledger](ledger.md)). **Neutrality:** no sector terms.

**Files:** `apps/web/src/dev-proxy.test.ts`, `apps/web/src/lib/data/` (`server.ts`, `source.ts`, `types.ts`, `fake.ts` and tests; the comment in `index.ts`), `apps/web/src/routes/knowledge/`, `apps/web/src/routes/workspace/[tab]/create/`, `apps/web/e2e/` (`server.ts`, `knowledge-server.spec.ts`, `knowledge.spec.ts`), `apps/web/playwright.config.ts` and `apps/web/vite.config.ts`.

**Docs:** this page, the web data contract, web-screens.md, api.md, state.md and a work-log entry.

**Out of scope:** retrying or removing a document (part 8); a progress bar for one large file.

**Depends on:** part 6 and the server's upload route (WP-KN-01). **Reviewer:** R3. **Size:** one branch, about 870 changed lines with its tests, docs and log, after the merge: over the plan's 430, mostly by the dev proxy's two fixes, the load's own `fetch` and the fake's new rules.

### WP-SK-05, part 1: installed skills on the fake

**Built** on `wp/WP-SK-05-skills-data`, with no pull request ([log](../log/2026/12/2026-12-19-wp-wp-sk-05-skills-data.md)), stacked on [WP-UI-09, part 5](#wp-ui-09-part-5-the-workspace-loses-its-knowledge). Step 14 of the build order, skills. The owner approved the plan on 2026-12-18 ("Yes to all"): WP-SK-05 is split, building `/admin/skills` and `/admin/skills/[skillId]`, while Skill Studio, permission diffs and usage signals become a Phase 3 package, planned, whose id R1 assigns. Later parts add the guard that lets a Skill Approver into `/admin/skills` alone, the Skills page, installing, a skill's page, and the removal of the workspace's skills.

**Goal:** the data the Skills pages read (web-screens.md, `/admin/skills` and `/admin/skills/[skillId]`), on the fake until the skills service (WP-SK-01 to WP-SK-04) serves it.

**Interface:**

- In `types.ts`: `SkillSource`, `SkillStatus`, `SkillScope`, `SkillPermissions`, `InstalledSkill`, `SkillList` and `SkillDetail`. The calls are `listInstalledSkills`, `getInstalledSkill`, `approveSkill`, `disableSkill` and `uninstallSkill` ([web data contract](web-data-contract.md#skills)); they don't clash with the workspace's skill calls, which go in a later part.
- The fake holds four stand-ins: two built-in skills, a third-party draft that runs a script and reaches the network, and one the organisation added, now disabled.
- A skill needing a tier-3 pack, running scripts or reaching the network needs two approvers (§7.27): the second must be someone else, and covers what the first did. Approving needs Skill Approver; a disabled skill starts its approvals again.
- Disabling takes effect at once; a built-in skill or a pack's can't be uninstalled.

**Acceptance tests:** Vitest (`fake.test.ts`), six tests:

- the stand-ins in order with their source, version, status, scope and permissions, and Skill Approver letting a person approve;
- one skill in full: instructions, files, findings, tests, versions and its ledger;
- one approval from a Skill Approver for the organisation, with its `skill.approve`, and anyone without the role refused;
- two approvers for a skill that runs a script and reaches the network: the same person twice refused, a second approval for other groups refused, then someone else's taken;
- approving for chosen groups by name, with none or an unknown group refused;
- disabling an approved skill and uninstalling a third-party one, each with its entry; a draft can't be disabled, nor a built-in skill uninstalled.

**Ledger:** `skill.approve`, `skill.disable` and `skill.uninstall`, in the skills group; the ledger doesn't define skill entries yet, so these names, with `skill.install`, are **proposed** (the owner's approval, 2026-12-18). **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`).

**Docs:** this page, the web data contract, web-screens.md (R1's question 8, decided) and a work-log entry.

**Out of scope:** the pages (later parts); installing (a later part); versions beyond the installed one, and permission diffs on update (the Phase 3 package).

**Depends on:** WP-UI-09, part 5. **Reviewer:** R3. **Size:** one branch, about 660 changed lines with its tests, docs and log, most of them the four stand-in skills and their tests.

### WP-SK-05, part 2: who may open the admin pages

**Built** on `wp/WP-SK-05-admin-access`, with no pull request ([log](../log/2026/12/2026-12-26-wp-wp-sk-05-admin-access.md)), stacked on [part 1](#wp-sk-05-part-1-installed-skills-on-the-fake).

**Goal:** a Skill Approver opens the Skills pages and nothing else in the admin area (the owner's decision of 2026-12-18); an Admin still opens every page, and anyone else goes home.

**Interface:**

- `mayOpenAdmin(route, role, roles)` in `routes/admin/access.ts` holds the rule. The admin layout's `load` asks it on every move within the admin pages, by the route's id, and sends a refused person home.
- `myAccessRoles()` on the data source gives the signed-in person's own access roles, none when signed out ([web data contract](web-data-contract.md)). The layout asks for them only for someone who isn't an Admin.
- **Not a security boundary:** the guard runs in the browser, on the roles the data source gives. The real backend must enforce the same rule on every call these pages make.

**Acceptance tests:** Vitest:

- `routes/admin/access.test.ts`, five, walking every admin page the route files name: a Skill Approver opens the two Skills pages and no other; an Admin opens all of them; a person with neither role, one waiting for approval and one signed out open none; a path that only starts like the Skills pages is refused.
- `fake.test.ts`, one: the signed-in person's own access roles, and none once they sign out.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/admin/` (`+layout.ts`, `access.ts`, `access.test.ts`), `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`).

**Docs:** this page, the web data contract, web-screens.md (who may open the admin pages) and a work-log entry.

**Out of scope:** the Skills page itself (part 3); a Skill Approver's way in to it from the app (part 4).

**Depends on:** part 1. **Reviewer:** R3. **Size:** one branch, about 190 changed lines with its tests, docs and log.

### WP-SK-05, part 3: the Skills page

**Built** on `wp/WP-SK-05-skills-page`, with no pull request ([log](../log/2026/12/2026-12-26-wp-wp-sk-05-skills-page.md)), stacked on [part 2](#wp-sk-05-part-2-who-may-open-the-admin-pages).

**Goal:** an Admin or a Skill Approver sees every installed skill: where it came from, whether it's approved and for whom, and what it may do (web-screens.md, `/admin/skills`).

**Interface:**

- `/admin/skills`, inside the admin frame and read-only for now: a table at default density with the skill and its `skill` glyph, its source, version, status, whom it's approved for and what it may do. A draft says how many approvals it still needs.
- `routes/admin/skills/words.ts` holds the plain words: `SOURCES`, `mayDo`, `approvedFor` and `statusOf`. The skill's page uses them too.
- States: skeleton rows while the list loads; a refusal with its reason; with only the built-in skills installed, the empty state under them.
- The admin strip gains Skills, after Users.

**Acceptance tests:** Vitest: `skills.test.ts`, three (each stand-in's row; loading, then a refusal; only the built-in skills) and `words.test.ts`, three (what a skill may do, whom it's approved for, how far a draft has come). Playwright, in `skills.spec.ts`, one: an Admin opens Skills from the admin strip and sees what each skill may do.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/admin/skills/` (`+page.ts`, `+page.svelte`, `words.ts` and their tests), `apps/web/src/routes/admin/+layout.svelte`, `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, web-screens.md (built so far) and a work-log entry.

**Out of scope:** a Skill Approver's way in from the app (part 4); the skill's page (part 5); approving, disabling, uninstalling and installing (later parts).

**Depends on:** part 2. **Reviewer:** R3. **Size:** one branch, about 420 changed lines with its tests, docs and log.

### WP-SK-05, part 4: a Skill Approver's way in

**Built** on `wp/WP-SK-05-approver-way-in`, with no pull request ([log](../log/2026/12/2026-12-26-wp-wp-sk-05-approver-way-in.md)), stacked on [part 3](#wp-sk-05-part-3-the-skills-page).

**Goal:** a Skill Approver who isn't an Admin reaches the Skills pages from the app, and isn't shown admin pages they can't open.

**Interface:**

- The user menu offers **Skills**, where an Admin has Admin Panel, to a person who holds Skill Approver and isn't an Admin. The shell asks for the person's access roles each time the menu opens; if they can't be read, the menu still opens, without the row.
- The admin strip shows each link only to a person who may open its page (web-screens.md, Admin): an Admin sees them all, a Skill Approver sees Skills alone.

**Acceptance tests:** Vitest: `user-menu.test.ts`, one more (Skills for a Skill Approver who isn't an Admin, and for nobody else) and `strip.test.ts`, one (the strip's links for an Admin and for anyone else). Playwright, in `skills.spec.ts`, one: an Admin adds a person and gives them Skill Approver; they sign in, open Skills from the user menu, see no other admin link, and go home when Back would have opened another admin page.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/ui/components/` (`UserMenu.svelte`, `AppShell.svelte`, `user-menu.test.ts`), `apps/web/src/routes/admin/` (`+layout.svelte`, `strip.test.ts`), `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, web-screens.md (who may open the admin pages) and a work-log entry.

**Out of scope:** the backend's own check (part 2).

**Depends on:** part 3. **Reviewer:** R3. **Size:** one branch, about 250 changed lines with its tests, docs and log.

### WP-SK-05, part 5: a skill's page

**Built** on `wp/WP-SK-05-skill-page`, with no pull request ([log](../log/2026/12/2026-12-26-wp-wp-sk-05-skill-page.md)), stacked on [part 4](#wp-sk-05-part-4-a-skill-approvers-way-in).

**Goal:** a person reads everything about a skill before anyone approves it (web-screens.md, `/admin/skills/[skillId]`), without the skill's own text running, loading or hiding anything.

**Interface:**

- `/admin/skills/[skillId]`, read-only for now, opened from its name on the Skills page: its source, version, status, whom it's approved for and by, and what it may do; what the scan found, each finding flagged or a note; then tabs for its instructions, files, tests, versions with full hashes, and ledger entries, each opening the ledger at that entry.
- Its instructions show as text or as written; each file opens to its text, as written. `SkillDetail`'s files carry their text for this ([web data contract](web-data-contract.md#skills)).
- `renderUntrusted(markdown)` in `lib/ui/markdown.ts`, for text nobody has vouched for: headings (under the page's own), lists, quotes and emphasis, and everything else as typed. Nothing in it is a link, loads from another host or is dropped: not a comment, a link's title, a code block's label or a table's extra cell.
- `asWritten(text)` shows each character that draws nothing, or reorders a line, by its number.
- States: skeleton rows while it loads; no such skill; a refusal with its reason.

**Acceptance tests:** Vitest: `markdown.test.ts`, eleven more (structure kept; images, links, styles, frames and forms as text; eight ways of hiding a line; characters that draw nothing, and entities), `skill.test.ts`, five (the facts and the scan; the instructions as text and as written; files, tests, versions and ledger; a skill with nothing flagged; loading, not found and refused) and `words.test.ts`, one more (the front matter told from the instructions). Playwright, in `skills.spec.ts`, one: from the Skills page to a draft's page, its flags, its script and its file as written.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/admin/skills/` (`[skillId]/`, `+page.svelte`, `words.ts` and their tests), `apps/web/src/lib/ui/markdown.ts` and its test, `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, the web data contract, web-screens.md (built so far) and a work-log entry.

**Out of scope:** approving, disabling and uninstalling (part 6); a skill's tests running live; `renderMarkdown`, which answers use and which let a remote image through until [the fix](#fix-outside-images-in-answers-and-people-who-share-a-name).

**Depends on:** part 4. **Reviewer:** R3. **Size:** one branch, about 760 changed lines with its tests, docs and log.

### WP-SK-05, part 6: approving, disabling and uninstalling a skill

**Built** on `wp/WP-SK-05-skill-actions`, with no pull request ([log](../log/2026/12/2026-12-26-wp-wp-sk-05-skill-actions.md)), stacked on [part 5](#wp-sk-05-part-5-a-skills-page).

**Goal:** a Skill Approver decides on a skill with everything about it in view (§7.27, steps 6 and 7; web-screens.md, `/admin/skills`), and every decision names its ledger entry.

**Interface:**

- On `/admin/skills/[skillId]`, under what the scan found: **Approve** for a draft or a disabled skill, **Disable** for an approved one, and **Uninstall** unless it's built in or a pack's. Without Skill Approver the page says approving needs the role.
- **Approve** asks for the whole organisation or chosen groups. Neither is chosen beforehand, except for the second of two approvers, who covers what the first did. A refusal (the same person twice, no group chosen) shows in the dialog.
- **Disable** and **Uninstall** each ask first and name the entry they write. The page then says what happened, with the entry's number; an uninstalled skill leaves that line and the way back.
- `SkillDetail` says whether the signed-in person may approve (`mayApprove`); `listInstalledSkills()` now gives the skills alone ([web data contract](web-data-contract.md#skills)).

**Acceptance tests:** Vitest: `actions.test.ts`, six (one approval, with nothing chosen refused first; chosen groups; two approvers, the same person refused; an Admin without the role; disabling a built-in skill, never offered for uninstalling; uninstalling, and a refusal). Playwright, in `skills.spec.ts`, one: two people approve the stand-in draft, then it's disabled and uninstalled; leaving the dialog with Escape returns to its button.

**Ledger:** shows `skill.approve`, `skill.disable` and `skill.uninstall`, proposed names from part 1. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/admin/skills/` (`[skillId]/+page.svelte`, `[skillId]/ApproveDialog.svelte`, `+page.svelte` and their tests), `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, the web data contract, web-screens.md (built so far; open question 13) and a work-log entry.

**Out of scope:** installing (parts 7 and 8); the backend's own checks, which must enforce every rule here itself.

**Depends on:** part 5. **Reviewer:** R3. **Size:** one branch, about 600 changed lines with its tests, docs and log.

### WP-SK-05, part 7: installing a skill on the fake

**Built** on `wp/WP-SK-05-install-data`, with no pull request ([log](../log/2026/12/2026-12-26-wp-wp-sk-05-install-data.md)), stacked on [part 6](#wp-sk-05-part-6-approving-disabling-and-uninstalling-a-skill).

**Goal:** the data the install dialog reads (§7.27, steps 1 to 5; web-screens.md, `/admin/skills`), on the fake until the skills service (WP-SK-01 and WP-SK-02) serves it.

**Interface:**

- In `types.ts`: `installSkill(files, signal)` and `SkillInstallStep`. A skill comes from its folder's files or from one zip, and each step gives its result as it ends: validate, scan, permissions, dependencies, then the draft with its `skill.install` entry. An error is the reason the step under way was refused, and nothing is kept.
- `SkillPermissions` also says whether a skill reads the documents its user can open and which tools it calls, as §7.27, step 3, asks; the Skills pages say both in words. A test has no result until it has run.
- `lib/data/skill-install.ts` holds the checks and `lib/data/zip.ts` reads the zip. What the checks take and refuse is in the [web data contract](web-data-contract.md#skills).
- The stand-in skills are written in the open format, under names it allows, and go through the same checks: what each is and asks for is read from its files alone.
- `lib/as-written.ts` holds the rule for characters a reader wouldn't see, which the scan now shares with the skill's page.

**Acceptance tests:** Vitest:

- `zip.test.ts`, five: stored and deflated files; a zip as Finder writes it, giving what its folder gives; not a zip, or cut short; too many files, too much in them, or a password; and a file that unpacks larger than it says.
- `skill-install.test.ts`, 41: what a folder gives and what it refuses; the front matter §7.27 writes, requests found wherever they are, and every kind of line refused because it could hide one; names, descriptions, versions and paths; what the scan flags; packages; and crafted files read at once.
- `fake.test.ts`, seven more: an install step by step with its entry; four refusals, each at its own step with nothing kept; once only, and for an Admin or a Skill Approver; and an install left before its last step.
- `as-written.test.ts`, two, moved from `markdown.test.ts`; one more for a finding shown as written; and the words for what a skill may do.

**Ledger:** `skill.install` (refs `skill` and `version`, the skill's hash as the output), one of part 1's proposed names. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`skill-install.ts`, `zip.ts`, `types.ts`, `fake.ts` and their tests), `apps/web/src/lib/as-written.ts` and its test, `apps/web/src/lib/ui/markdown.ts` and its test, `apps/web/src/routes/admin/skills/` (`words.ts`, `[skillId]/+page.svelte` and the tests), `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, the web data contract and a work-log entry.

**Out of scope:** the install dialog (part 8); updating an installed skill, which comes with permission diffs in the Phase 3 package; running a skill's tests, installing its packages and everything else only the server can do.

**Depends on:** part 6. **Reviewer:** R3. **Size:** one branch, about 1,250 changed lines, over half of them tests, docs and log.

### WP-SK-05, part 8: installing a skill from the Skills page

**Built** on `wp/WP-SK-05-install`, with no pull request ([log](../log/2026/12/2026-12-27-wp-wp-sk-05-install.md)), stacked on [part 7](#wp-sk-05-part-7-installing-a-skill-on-the-fake).

**Goal:** an Admin or a Skill Approver installs a skill from its folder or a zip of it and sees each step's result as it comes (§7.27, steps 1 to 5; web-screens.md, `/admin/skills`).

**Interface:**

- **Install a skill** on the Skills page opens a dialog with **Choose a folder** and **Choose a zip**. Choosing starts at once.
- The steps show in order, one at work at a time: Validate (name, version and how many files), Scan (how many findings its approver should weigh), Permissions (what it may do, in words), Dependencies, then Draft, which names its ledger entry and opens the skill's page. The findings themselves are on that page.
- A refusal shows at its step, with why and "Nothing was installed."; another choice starts again, the same folder included.
- A press outside doesn't close the dialog while it works. Closing it before the last step stops the install, and nothing is kept.
- The table reads itself again once the draft is in and stays in place while it does.
- `Dialog` tells its owner whenever it closes, by its own close button too. Before, only Esc and a press outside did, so on a skill's page Approve did nothing after its dialog had been closed by the button.

**Acceptance tests:**

- Vitest: `install.test.ts`, four: each step with its result, the draft's entry and the skill in the table; a refusal at its step, then the same folder put right; a zip through its own button; and an install left before its last step. `surfaces.test.ts`, one more: a dialog tells its owner once when it closes, by its button as by Esc.
- Playwright (`e2e/skills.spec.ts`, desktop and tablet): a folder with no `SKILL.md` is refused at Validate; with one it goes step by step to a draft that's in the table.

**Ledger:** `skill.install`, from part 7. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/admin/skills/` (`InstallDialog.svelte`, `+page.svelte`, `install.test.ts`), `apps/web/src/lib/ui/components/` (`Dialog.svelte`, `surfaces.test.ts`), `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, web-screens.md, the web data contract, the design system and a work-log entry.

**Out of scope:** updating an installed skill (the Phase 3 package); trying a draft in a run (WP-SK-03); the real installer (WP-SK-02).

**Depends on:** part 7. **Reviewer:** R3. **Size:** one branch, about 550 changed lines, over half of them tests, docs and log.

### WP-SK-05, part 9: the workspace loses its skills

**Built** on `wp/WP-SK-05-remove-workspace-skills`, with no pull request ([log](../log/2026/12/2026-12-27-wp-wp-sk-05-remove-workspace-skills.md)), stacked on [part 8](#wp-sk-05-part-8-installing-a-skill-from-the-skills-page). The owner's decision (2026-12-18): `/admin/skills` replaces the workspace's skills, and the old addresses go there.

**Goal:** one place for skills, so the model editor offers approved ones only. The workspace keeps Models, Prompts and Tools.

**Interface:**

- `/workspace/skills`, `/workspace/skills/create` and `/workspace/skills/[id]` redirect to `/admin/skills`, before anything is read. Someone who may not open Skills goes home from there ([part 2](#wp-sk-05-part-2-who-may-open-the-admin-pages)).
- The workspace's tab row has three tabs, and `workspaceCounts()` no longer counts skills.
- The model editor's Skills picker lists the approved skills by name and description, never a draft or a disabled one. The help under its Skills and Knowledge pickers no longer names workspace tabs that are gone.
- `listInstalledSkills()` gives an Admin or a Skill Approver every skill. Anyone else, since whoever may make a model opens the model editor, gets the approved ones for the organisation or for a group they're in. The server must keep the same rule: the picker is not a security boundary.
- Removed: the workspace's `Skill` type and its six calls (`listSkills`, `getSkill`, `createSkill`, `updateSkill`, `setSkillActive`, `deleteSkill`), with the fake's part of them; `SkillList`, `SkillRow` and `SkillEditor`; and `lib/ui/skills.ts`, which read and saved skills as files.
- Kept: the groups' Skills permission switches, an admin setting for the server's skills.

**Acceptance tests:**

- Vitest: `workspace.test.ts` (three tabs with their counts); `fake.test.ts` (the counts without skills; the skills list for someone who manages none, before and after joining a group); `approved-skills.test.ts` (the new-model page's skills without the draft and the disabled one).
- Playwright (`e2e/skills.spec.ts`, two more): the three old addresses land on `/admin/skills`; the model editor's Select Skill offers the two approved skills and neither of the others.
- The tests of the removed code go with it: the skill components' suite, the skill files' tests and the fake's two tests of the old skills. What they tested no longer exists, so no check is weakened.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/routes/workspace/` (`+layout.svelte`, `[tab]/`), `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`), `apps/web/src/lib/ui/components/` (`ModelEditor.svelte`, `WorkspaceTabs.svelte`, `workspace.test.ts`, and the removed components and test), `apps/web/src/lib/ui/` (`skills.ts` and its test, removed), `apps/web/src/app.d.ts`, `apps/web/e2e/skills.spec.ts`.

**Docs:** this page, the web data contract, web-screens.md (built so far), the design system (the help under a picker) and a work-log entry.

**Out of scope:** Skill Studio, permission diffs and usage signals (the Phase 3 package, planned); a chat using a skill (WP-SK-03).

**Depends on:** part 8. **Reviewer:** R3. **Size:** one branch, about 1,300 changed lines, nearly all of them removed code.

### WP-UI-15, part 5: people and each person's own roles from the server

**Built** on `wp/WP-UI-15-people-on-server`, with no pull request ([log](../log/2026/12/2026-12-27-wp-wp-ui-15-people-on-server.md)). The branch joins `wp/WP-UI-09-collections-on-server`, the top of the backend stream's web branches, to the finished Knowledge and Skills work now on `4ce-core`, so it merges after that branch. The frontend owner approved the plan on 2026-12-27.

**Goal:** People lists the accounts that are really on the server, and each person gets the screens their own access roles allow.

**Interface:**

- `serverPeople()` in `server.ts` gives `listUsers`, `addUser`, `updateUser`, `deleteUser` and `restoreUser`, and `serverSession()` gains `myAccessRoles`; a dev build takes all six from them.
- `createFakeSource({ roles })`: the stand-in data asks for the signed-in person's access roles where a server knows them. So the screens still on it (Skills, approvals, Pack Studio, the sign-off of a run with a higher role) go by the real person's roles in a dev build.
- `myAccessRoles(fetch?)` takes a load function's `fetch`, as `currentUser` does; the admin pages' guard ([WP-SK-05, part 2](#wp-sk-05-part-2-who-may-open-the-admin-pages)) passes its own.
- `AdminUser.lastSignIn` is new and `lastActive` optional, since the server keeps when someone last signed in and not when they last did anything. `lastSeen(person)` in `lib/ui/ago.ts` says which one a row shows.

**Inputs and outputs:**

- `listUsers` sends `GET /api/admin/users`: each account's name (its email, when it has none), email, role as the session gives it, when it was made and its last sign-in. Overview's Last Active column reads "Signed in 2 hours ago" or "Never signed in", sorts by it, and shows nobody as online.
- Adding, editing, deleting and restoring a person send nothing and say why, and what to do instead: the server has no route for the first two, and never deletes anyone ([ADR-0048](../adr/0048-managing-accounts.md), point 12). A refused delete keeps the person listed; an import says it on each row.
- A refused list shows the server's message in place of the rows, on Overview and in a group's Users tab, and the People tabs go without their counts.
- `myAccessRoles` reads `GET /api/auth/session`: none for someone signed out or when no server answers. Like the other session calls, it never dispatches `change`.
- Both lists keep a long email in its column, and scroll sideways in their own box instead of widening the page.
- A demo build keeps the stand-in people and their roles.

**Still stand-in:** the groups, so a skill approved for a group isn't offered to its real members; a person's Chats and Preview Access; and the name on what is done on stand-in screens, which is the stand-in person's (a skill approved by anyone reads "Approved by Asha Rao").

**Acceptance tests:**

- Vitest: `server.test.ts` (the person's own roles, none signed out; the list mapped, with no last activity; no request to add, edit or delete); `source.test.ts` (a dev build and its stand-in checks go by the server's roles); `fake.test.ts` (given roles replace its own); `ago.test.ts` (activity, else sign-in, else never); `people-view.test.ts` and `groups-view.test.ts` (the times, the order, a refused list, a refused delete); `people-page.test.ts` (the counts, and none when the list is refused).
- Playwright (`e2e/people-server.spec.ts`, against a real server): Overview lists the server's accounts, none of the stand-in people, and says why one can't be deleted; someone who is only a Skill Approver opens Skills, may approve there, and is sent home from People; a long email stays in its column and neither list widens the page at 820 px.

**Ledger:** nothing new. **Neutrality:** no sector terms.

**Files:** `apps/web/src/lib/data/` (`server.ts`, `source.ts`, `fake.ts`, `types.ts` and tests), `apps/web/src/lib/ui/` (`ago.ts`, `components/PeopleList.svelte`, `GroupEditor.svelte`, `AccessList.svelte` and tests), `apps/web/src/routes/admin/` (`+layout.ts`, `users/[tab]/`), `apps/web/e2e/` (`account.ts`, `server.ts`, `people-server.spec.ts`) and `apps/web/playwright.config.ts`.

**Docs:** this page, with [the routes the next screens need](#routes-the-next-screens-need); the web data contract, web-screens.md, the design system (a table's width; the people list), api.md, ADR-0046, `state.md` and a work-log entry.

**Out of scope:** adding, editing and stopping people, and groups, on the server ([proposed](#people-and-groups-next)).

**Depends on:** part 4, [WP-UI-09, part 7](#wp-ui-09-part-7-collections-and-uploads-from-the-server) and [WP-SK-05, part 9](#wp-sk-05-part-9-the-workspace-loses-its-skills). **Reviewer:** R3. **Size:** one branch: the merge, then about 670 changed lines with their tests.

### Fix: outside images in answers, and people who share a name

**Built** on `fix/WP-UI-15-outside-images-and-namesakes`, with no pull request ([log](../log/2026/12/2026-12-27-fix-wp-ui-15-outside-images-and-namesakes.md)), from `4ce-core` at `5c7b6c59`. The owner asked for both (2026-12-27), as neither waits on the backend and the first had to be closed before real answers show.

**Problem:**

- **An answer could load a picture from any website.** Opening the answer then told that website someone was reading it, while the page said no external connection was made. A table's background, a styled line and a video's poster did the same. A model can write such an address itself, or repeat one from a document it read.
- **The Access roles tab's dialogs gave only a person's name.** With two people of one name, an Admin could change the wrong one's roles, or lock the wrong one out.

**Fix:**

- **A link where the picture was.** `renderMarkdown` puts "Image: " and the picture's text in its place, or "Image" when it has none. It opens in a new tab, like any other link. With no address, or inside a link already, only the words show.
- **An answer keeps only what it needs:** markdown's own tags, those that change how a line reads (`sup`, `sub`, `s`, `div`) and our chips. The only address left is a link's, and nothing is fetched until a person presses it. Any other tag goes and its text stays.
- **It holds wherever an answer is drawn,** as one function draws them all: the chat, the run view, the audit sheet, the sign-off panel, the details panel and channel messages.
- **The dialogs name the person by their email.** Edit roles gives it under the title, where a screen reader says it as the dialog opens. Lock and Unlock say it in the line under their question, as "asha@example.org won't be able to sign in until unlocked."

**Tests:** `markdown.test.ts`, four more: nothing left to fetch or send to another host but links; a link where a picture was, named by its text or its title, and none that would run; a linked picture keeping its own link; powers, struck-out text, line breaks, tasks and separate blocks kept. `access-list.test.ts`, one more: the three dialogs, with two people of one name. `e2e/outside-images.spec.ts`: a message with three outside pictures asks no other host for anything. Each failed before its fix, except the last of the four, which guards what must stay.

**Not changed:** the app sets no content security policy, a second lock the server could add when it serves the UI. A picture written into the answer itself isn't drawn either. An answer can still write a button that looks like a citation chip, with words of its own, for a source the run doesn't have.

**Reviewer:** R3.

## When `apps/web` lands on `4ce-core`

The first PR that adds `apps/web` also wires it into the repository's checks. In the same PR:

- [ ] **Node 24 LTS** (ADR-0035 §1) in the README's setup and in CI. The README is done (2026-11-04). CI is not: `ci.yml` must add a Node 24 step and a Playwright browser install before `just check` passes there, and that change is for a human.
- [x] **just recipes** for installing (`npm ci`), format, lint and types (prettier, eslint, svelte-check), unit tests (vitest) and browser tests (Playwright), all inside `just check`: `web-install`, `web-format`, `web-lint` (which also runs the design lint), `web-test` (which also runs the icon-generator and design-lint tests), `web-e2e` and `web-dev`. `just setup` runs `npm ci` (2026-11-04).
- [x] **The repo check learns the frontend's naming:** PascalCase components and their `.test.ts` files, SvelteKit's route files, the web app's formatter config and message project, and colocated or `e2e/` tests are accepted by `tools/repo_check.py`, with tests (2026-11-04). Modules stay kebab-case, so there is no camelCase rule.
- [ ] **The licence gate reads the npm SBOM:** generate it with `@cyclonedx/cyclonedx-npm` into `build/sbom/` and pass it to `tools/licence_gate.py`, which already checks any CycloneDX SBOM. ADR-0036 must be decided first.
- [ ] **Dependabot** gains the npm ecosystem, targeting `4ce-core`.
- [ ] **`.gitignore`** gains `apps/web/src/lib/api/` (generated).
- [ ] **The server serves the built UI** (ADR-0035 §2: every path that isn't `/api` returns the fallback page). This is a backend change in `apps/server`; ask the backend stream.
- [ ] **This page** moves from `planned` to `active`, and describes what was built.

## How to work alongside the backend stream

- **Start each session with `just sync`.** Work on a branch named `wp/<WP-id>-<short-title>` off `4ce-core`, never on `4ce-core` itself.
- **Small Conventional Commits** (`feat(web): add the sign-in screen`), `just check` green, then a pull request into `4ce-core` with one work-log entry (`just new-doc log <branch-name>`).
- **Contract changes go through this page.** If a screen needs an endpoint or a field, propose it here first; the backend stream builds to it. What the screens need now is in [the next section](#routes-the-next-screens-need).
- **Everything else** about working in the repository is in [CONTRIBUTING](../../CONTRIBUTING.md) and the [repository rules](repository.md).

## Routes the next screens need

**Proposed on 2026-12-27 by the frontend owner (R3), for the backend owner (R1) to accept or change. None of it is built.** It comes from what the screens already read ([web data contract](web-data-contract.md)), in the server's own conventions ([API](api.md)): snake_case JSON, ISO times in UTC, UUID ids, the error envelope, the CSRF header on every write, and an approved account for every route but the check of a release. A name such as `Approval` is a type in [`types.ts`](../../apps/web/src/lib/data/types.ts), whose fields the JSON carries in snake_case. Only `server.ts` in the web app knows the wire, so any name, field or status here can still change: change it on this page and the web follows.

In this order, so each step is useful by itself:

1. **A chat answered directly.** A person asks, the model answers and the chat is kept. It needs no agents, because the [model gateway](models.md#calls) can already stream a chat, and no live socket. It comes first because the home page's Send does nothing until it exists.
2. **The live socket,** in place of the app asking again every two seconds.
3. **The whole run** (WP-RT-01): its stages, sources, sign-off, decision and receipt, and the approval queue.
4. **[People and groups](#people-and-groups-next), [skills](#skills-next), then [the rest](#the-rest-of-the-screens).**

### Chat and runs, first

| Method and path | Step | Body or answer | The web's call |
| --- | --- | --- | --- |
| `GET /api/chats` | 1 | `{"chats"}`: the person's own, the most recently updated first | `listChats()` |
| `POST /api/chats` | 1 | sends `{"question"}`; answers 201 `{"chat", "run"}`: a new chat and the run answering it | a new one, for the home page's Send |
| `GET /api/chats/{id}` | 1 | `{"chat", "runs"}`: the chat and every run in it, oldest first | `getChat(id)` |
| `POST /api/chats/{id}/runs` | 1 | sends `{"question"}`; answers 201 with the run | `ask(chatId, question)` |
| `GET /api/runs/{id}?after=` | 1 | the run, with only its events numbered above `after`; all of them without it | `getRun(id)`, and `followRun(id, after)` until there is a socket |
| `POST /api/runs/{id}/cancel` | 1 | 204, also for a run that has already ended, so Stop never fails | `cancelRun(id)` |
| `/ws` | 2 | [the live socket](#the-live-socket) | `followRun(id, after)` |
| `POST /api/runs/{id}/decision` | 3 | sends `{"outcome", "reason"}`; answers 204, and the decision itself arrives as an event | `decide(runId, outcome, reason)` |
| `GET /api/approvals` | 3 | `{"approvals"}`: the runs waiting for sign-off that the person may see, the longest waiting first, each an `Approval` | `listApprovals()` |

There are two shapes. A chat, as the sidebar lists it:

```json
{
  "id": "01a2b0c4-5d1e-7a30-8f21-3c9d5e7a1b02",
  "title": "What does the handbook say about travel?",
  "updated_at": "2026-12-27T09:14:12.480Z",
  "outcome": "direct"
}
```

And a run, which is one question and everything that happened in answering it:

```json
{
  "id": "01a2b0c4-5d44-7c11-9e0b-6a1f2d3c4b5a",
  "chat_id": "01a2b0c4-5d1e-7a30-8f21-3c9d5e7a1b02",
  "question": "What does the handbook say about travel?",
  "asked_at": "2026-12-27T09:14:05.100Z",
  "finished": true,
  "events": [
    { "seq": 1, "at": "2026-12-27T09:14:05.620Z", "type": "delta", "text": "Book trips " },
    { "seq": 2, "at": "2026-12-27T09:14:05.810Z", "type": "delta", "text": "two weeks ahead." },
    { "seq": 3, "at": "2026-12-27T09:14:12.460Z", "type": "direct", "model": "chat-model:latest", "seconds": 7.3 },
    { "seq": 4, "at": "2026-12-27T09:14:12.480Z", "type": "done" }
  ]
}
```

- **A run goes on by itself.** The `POST` that starts it answers at once, before the model has written anything, and closing the page stops nothing: only `cancel` does. What was written before a stop is kept.
- **Every run ends,** with `done`, `stopped` or `error`. One the server lost, by restarting, ends with `error`; otherwise its chat could never be asked again.
- **A chat is its runs in order.** The web makes a question and its answer out of each run, so the server keeps no separate messages, and a chat opened again shows exactly what was seen live.
- **The answer's text is its run's `delta`s joined,** from the last `replan` on: a later try starts the text again. The server sends no other copy of it.
- **`outcome`** is how the chat's last run ended: `released`, `withheld`, `interrupted` (stopped, or an error), `done`, `direct`, or null while it hasn't ended, which includes waiting for sign-off.
- **`seq` only has to go up within a run.** The web asks for what comes after the last number it saw, so the server may join a finished run's `delta`s into one event with the last one's number.
- **`at` is to the millisecond,** because the rail times each stage in tenths of a second.

**The events** are those of the [web data contract](web-data-contract.md#stream-events), each a `StreamEvent`, with roles named as the server names them (`Reviewer`). Step 1 needs only `delta`, `direct`, `done`, `stopped` and `error`. Three things are new, and one is stricter:

- **`direct`** (`model`, `seconds`), once, just before `done`: the model answered by itself, with no agents. Today only a stored message says so, so a live direct answer would get its label only when the chat is opened again.
- **`verdict`** (`pass`, `fail` or null) on the Challenger's `status`. The rail now looks for "pass" or "fail" in the description, which any other wording breaks.
- **`code`** on `error`, beside `message` and `advice`: one of the [error codes](api.md#errors), such as `model_unavailable`. As there, `message` is for the person and never carries the cause, the model server's address or any text from it.
- **A `source`'s `index` once per run,** even when two stages use the same source: it is the `[n]` in the answer.

### The live socket

One socket per browser tab (ADR-0035 §3) for every run the tab is following:

- **The app sends** `{"follow": "<run id>", "after": 12}` and `{"unfollow": "<run id>"}`.
- **The server sends** each event as the run route gives it, with its run: `{"run": "<run id>", "seq": 13, "at": "…", "type": "delta", "text": "…"}`. First come those already kept above `after`, then each new one, with none lost in between.
- **The events come from the run store.** [Live state](live.md#rules-for-code-that-uses-it) can say that there is something new, but it has no replay and must not carry an answer's text.
- **A run the person may not see,** or that doesn't exist, answers `{"run": "<run id>", "error": {"code": "run_not_found", "message": "…"}}`. The socket stays open for the others.
- **Opening it** needs an approved account's session cookie, as any route does, and an `Origin` on the server's own host, because a socket can't send the CSRF header. `apps/server/tests/test_guard.py` already lists any socket that skips the guard.
- **When the session ends, or a role that let the person see a run is taken away,** the socket must stop too, as the next request would. If it closes with a code of its own (4401 proposed) the app can tell that from a dropped connection, and asks the session again instead of reconnecting endlessly.

### What the server must check

The browser's checks only decide what to show. They protect nothing.

- **Who may see a chat or a run:** the person who started it, a Reviewer who may decide it, and an Auditor, who only reads ([the run view](web-screens.md#runsrunid-run-view)). For anyone else it is 404 `chat_not_found` or `run_not_found`, the same as one that doesn't exist.
- **A question:** a blank one, or one longer than the server allows, is 422 `validation_failed`. A chat whose last run hasn't ended takes no new one: 409 `run_in_progress`.
- **A decision** (`released` or `withheld`) is refused:
  - on a run that isn't waiting for sign-off: 409 `run_not_waiting`;
  - from someone without the gate's role, or the higher role an authority rule asks for: 403 `forbidden`, naming it in `role`;
  - when the person who started the run releases it and maker-checker applies: 403 `own_run`. They may still withhold it;
  - when the same person approves twice under the two-person rule: 409 `already_approved`. The first of the two approvals keeps the run waiting and sends `sign-off` again, with `approved_by` naming who gave it;
  - with a blank `reason`: 422 `validation_failed`. `withheld` with a reason is a return.
- **Who decided** comes from the session, never from the request.
- **The ledger:** starting, stopping and deciding a run each write an entry ([ADR-0039](../adr/0039-every-action-writes-a-ledger-entry.md)). The receipt's `ledger` is the decision's.

The stand-in data checks the gate's role only when an authority rule asks for a higher one, so on it anyone can release an ordinary run. The server will be the first to check it.

### To settle

| Question | Proposed |
| --- | --- |
| Who may ask? The [screens](web-screens.md#-new-chat) say an Author starts runs, and a Viewer may ask where policy allows | Every approved account may ask and be answered directly (step 1). Only an Author may start a run of the agents (step 3). With Authors only, a new server's first Admin would have to give themselves the role before the first question |
| Which model answers directly? No setting names one | A server setting. The composer has no model picker, so the web sends none |
| What does Try again do after a stopped answer? | Starts a new run in the same chat, which keeps the stopped one. The app now drops it from the page |
| What is a chat called? | Its first question, cut to one line. A better title can come later without the web changing |
| When is the list paged? | Not at first. Then `?before=` and `?limit=`, once someone's list is long |
| May an Admin read other people's chats? People's list offers it, on stand-in data | Not asked for here. The owner decides first |

Archiving, deleting, exporting and importing chats stay on stand-in data until they come up here.

**The web's part before the first real answer shows** (R3): an answer must load nothing from another host. Its markdown can hold an image today, and showing one tells that host who is reading ([found on the skill page's branch](../log/2026/12/2026-12-26-wp-wp-sk-05-skill-page.md#known-limits-and-follow-ups)).

**The web's part, once these exist** (R3): `serverRuns()` in `server.ts`, and a call that starts a chat; the home page's Send; showing a refused question, Stop or decision, which no screen handles yet; starting the text again at a `replan`; Try again keeping the stopped answer; the sign-off panel showing Approve only to someone with the gate's role; and `/ws` in the dev server's proxy, sent on with the server's own `Origin`.

### People and groups, next

People's Overview and Access roles read `GET /api/admin/users`, and a dev build refuses every change but roles ([WP-UI-15, part 5](#wp-ui-15-part-5-people-and-each-persons-own-roles-from-the-server)). What is missing is what [ADR-0048](../adr/0048-managing-accounts.md) lists as next, and groups:

| Method and path | Body or answer | The web's call |
| --- | --- | --- |
| `POST /api/admin/users` | sends `{"email", "name", "password", "roles"}`; answers 201 with the person and `ledger` | `addUser(person)`, and each row of a CSV import |
| `PATCH /api/admin/users/{id}` | also takes `name`, `email`, `password` and `is_active`, changing only what it is sent; stopping the last active Admin from signing in is 409 `last_admin`, as taking their role is | `updateUser(id, change)`, `setLocked(id, locked)` |
| `GET /api/admin/users` | also gives each person's `groups` (`id`, `name`), and `last_active_at` if keeping it is cheap; without it the list shows the last sign-in | `listUsers()`, `listAccess()` |
| `GET` and `POST /api/admin/groups`, `PATCH` and `DELETE /api/admin/groups/{id}` | a `Group`: `id`, `name`, `description`, `share`, `permissions` and `members`; each change also answers `ledger` | `listGroups()`, `createGroup(draft)`, `updateGroup(id, draft)`, `deleteGroup(id)` |
| `PUT` and `DELETE /api/admin/groups/{id}/members/{user_id}` | 204; adds or removes one person | `setGroupMember(group, user, member)` |

- **No route deletes a person** (ADR-0048, point 12). The web's Delete will become stopping someone from signing in, and the Add User window will ask for access roles in place of admin, user or pending (R3).
- **What a group allows** is a design decision for R1: the server has no groups yet, and an approved skill can reach one.

### Skills, next

For WP-SK-01, WP-SK-02 and WP-SK-04. The screens are built, on stand-in data ([WP-SK-05](#wp-sk-05-part-3-the-skills-page) and its later parts):

| Method and path | Body or answer | The web's call |
| --- | --- | --- |
| `GET /api/skills` | `{"skills"}`, each an `InstalledSkill` | `listInstalledSkills()` |
| `GET /api/skills/{id}` | a `SkillDetail`: its instructions, files, scan findings, tests, versions and ledger entries, and `may_approve` | `getInstalledSkill(id)` |
| `POST /api/skills?name=` | sends one zip as the raw body, as a document's upload does; answers 201 with each step's result and the draft, or 422 with the step that refused it and why | `installSkill(files)` |
| `POST /api/skills/{id}/approve` | sends `{"scope"}`, `"organisation"` or a list of group ids; answers with the skill and `ledger` | `approveSkill(id, scope)` |
| `POST /api/skills/{id}/disable` | the skill and `ledger` | `disableSkill(id)` |
| `DELETE /api/skills/{id}` | `ledger`; a built-in skill or a pack's is refused | `uninstallSkill(id)` |

- **Who gets which skills:** an Admin or a Skill Approver gets every one. Anyone else gets the approved ones that reach them, since the model editor offers what this list gives, and the picker is not a security boundary.
- **Approving** needs Skill Approver, and two different people where the skill needs a tier-3 pack, runs scripts or reaches the network.
- **A folder** is chosen file by file in a browser, so the web will pack it into one zip first (R3).

### The rest of the screens

Each keeps its stand-in data until its server side is built. These have a proposed route, here or in their own part of this page:

| Screen | Route |
| --- | --- |
| Evidence review | `GET /api/evidence/{evidence_id}`, and `POST …/observations/{observation_id}/verify` and `/correct` |
| A run's assessment | `GET /api/runs/{run_id}/assessment` |
| Cases | `GET /api/cases` and `GET /api/cases/{case_id}` |
| A run's evidence pack | `GET` to see it and `POST` to export it, on `/api/runs/{run_id}/evidence-pack`; a denied export is 403, naming the policy |
| Checking a release | `GET /api/verify/{fingerprint}?at=`, open to someone signed out, who is given no run, subject or approver |
| The ledger | `GET /api/ledger`: the latest entries, the chain's state and the latest checkpoint |
| Packs | `GET /api/packs`, `GET /api/packs/{id}`, `PATCH /api/packs/{id}` with `active`, and the working pack |
| Sovereignty | `GET /api/sovereignty` |

Pack Studio, notes, channels, calendar, automations, the playground, analytics, evaluations, the workspace and a person's own settings and usage come up here when their turn does.
