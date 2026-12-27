---
title: "Accounts, part 1: the sign-up endpoint"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-24
branch: wp/WP-ID-02-signup-endpoint
pr: null
work_package: "WP-ID-02, part 1"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, identity, security]
---

# Accounts, part 1: the sign-up endpoint

## What changed

- **`POST /api/auth/signup`** (`apps/server`) takes `{"email", "password", "name"}` and calls `sign_up` ([identity](../../../architecture/identity.md#signing-up)), with `allowed` from `FOURCE_SIGNUP` and the client address, which a refusal's entry holds only as its keyed hash. It answers exactly as sign-in does: the same body, whose user has no roles, and the same two cookies ([API](../../../architecture/api.md#endpoints)).
- **Refusals:** 403 `signup_closed`; 409 `setup_needed` and `email_taken`; 422 `weak_password`, `invalid_email` and `validation_failed`; 429 `rate_limited`; 503 `rate_limit_unavailable` and `setup_incomplete`. The contract declares 403, 409, 422, 429 and 503 for the route.
- **One path for both forms:** sign-in and sign-up run through `run_sign_in`: the attempt counted against the client address, the form's action in an organisation session, then the cookies and the answer. So a database that isn't set up, or not migrated as far as this version needs, answers both with 503 `setup_incomplete`.
- **One budget per client address:** a sign-up counts against `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE` together with the sign-ins from that address (key `signin:<address>`), so switching forms buys no more tries. The attempt that goes over is recorded as `identity.signin.throttled`, as before.
- **Wording:** over the limit, sign-in, setup (in the next branch) and sign-up all say "Too many attempts from this address. Try again in a minute.", the one wording the owner chose on 2026-12-25; until then sign-in kept its own message. When the limit can't be checked, each form says what is paused ([ADR-0048](../../../adr/0048-managing-accounts.md), point 10): sign-up says "Signing up is paused: the server can't check its rate limit. Try again in a minute."

## Why

WP-ID-02, part 1 (ADR-0048, point 5): the endpoint for the sign-up the last branch added to `core/identity`. Sharing sign-in's path keeps one place that counts attempts and turns a missing table or column into `setup_incomplete`.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/routes/auth.py` | `POST /api/auth/signup`, `SignUpRequest`, `run_sign_in`, `Refusals`, `client_address` |
| `apps/server/tests/test_api.py` | sign-up's answer, its refusals, the shared budget, each form's words, the contract |
| `docs/architecture/` (`api`, `identity`, `live`), `docs/state.md`, `docs/log/README.md`, this entry | what changed |

## How it was verified

Each new test was seen failing before the code that makes it pass, run with `.venv\Scripts\python.exe -m pytest apps/server/tests/test_api.py -q -p no:cacheprovider -m "not postgres and not redis and not minio"` (the selection `just test` makes) at each commit as pushed:

- Sign-up answers as sign-in does, and says why it refused: at `fec9428e`, 7 failed, 70 passed: the five sign-up cases, and the two contract tests, which now list the route.
- The shared budget: at `573ee54c`, 8 failed, 70 passed: the same seven and the budget test. The two sign-in tests that now also check sign-in's words pass, as the code before already says them; they fail if sign-in takes sign-up's words (below).
- With the route, at `83a602ed`: 78 passed.
- Sign-up's refusals from setup and from sign-in's path (setup still open, a database not set up, a rate limit that can't be checked): at `203e99dd`, 81 passed. They passed when added, since the route already meets them, so each was then seen failing with its path broken at run time, no file changed: `setup_open` always false, `SetupIncomplete` swapped for a plain exception, and `RateLimitUnavailable` likewise, each 1 failed and 2 passed of the three. Swapping the two forms' words the same way fails both tests of sign-in's words, and both of sign-up's.

Then `just check` at `66eb9e58`, one recipe at a time, on Windows 11:

- `lint`: 287 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs`, `licences` and `secrets` (gitleaks over the whole history) pass.
- `test`: 872 passed, 100 deselected in 146 s; the deselected ones are the PostgreSQL, Redis and MinIO tests, run apart.
- `pytest -m postgres`, what `just test-postgres` runs: 47 passed in 32 s against a local PostgreSQL 18.6, the version CI uses, with the local plugin that sets asyncio's selector event loop, which psycopg's async mode needs on Windows. The Redis and MinIO tests have not run here: the rate limit's Redis store is unchanged, and `test_api.py` checks the endpoint against the in-memory one.
- `web-e2e`: 101 passed in 1.8 min: 49 desktop, 49 tablet, and the `server` project's 3 against this branch's server.
- `web-lint` and `web-test` ran once for this stack, in the main checkout at `0d542b27`: ESLint, Prettier and the design lint clean, and svelte-check 0 errors and 0 warnings in 1,581 files; 742 passed in 119 files, and the tools' 21 in 3. This branch changes nothing in `apps/web/` or `tools/`.

After the review (2026-12-25), two changes. A refused sign-up is now tested to keep the keyed hash of its client's address (`eda34164`), which no test checked: the test passed as written, and with the route passing "unknown" for the address it failed. Sign-in now says the over-the-limit message that setup and sign-up say (`cc259124`): the test, changed first, failed, and then `test_api.py` gave 81 passed. The `Refusals` docstring, which names the three forms' wording, is corrected on branch 6 (`bea8f66d`), which last changed it.

`just check` at `cc259124`, one recipe at a time: every step passed (`lint`, `imports`, `repo-check`, `neutrality`, `docs`, `licences`, `secrets`, `test` and `web-e2e`); `test` gives 872 passed, 100 deselected (the PostgreSQL, Redis and MinIO tests), and `web-e2e` 101 passed. `web-lint` and `web-test` are as above.

## Decisions

- [ADR-0048](../../../adr/0048-managing-accounts.md), proposed: this branch builds the endpoint of point 5, and point 10 for sign-up: one budget per client address with sign-in, and its own words for the two refusals. November's build gave every form one wording, which changed the sign-in messages the web app shows; the review of that build asked to keep them. Point 10 had proposed that setup and sign-up word their own; on 2026-12-25 the owner chose one wording for all three over the limit, which sign-in now says (`cc259124`).
- Sign-up shares sign-in's budget rather than having its own, so the per-address limit is one number of tries whichever form is used. Behind a proxy that isn't named, every client shares one count, and a flood of sign-ups blocks everyone's sign-in for a minute, as a flood of sign-ins already does ([live state](../../../architecture/live.md)).

## Docs updated

`docs/architecture/api.md` (the route, its body and refusals, the shared budget, the error rows sign-up raises, `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`, `FOURCE_SIGNUP`, migrating), `identity.md` (sign-ups on the lockout's count, people asking for an account, the endpoint that calls `sign_up`, the probing limit, the throttled entry's row), `live.md` (one count for both forms, the throttled entry, both failing closed), `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- The web app doesn't call the endpoint yet; `apps/web` is the web stream's. Its sign-up should post `{"email", "password", "name"}` and show the message of 403 `signup_closed`.
- The web app's test of its server client (`apps/web/src/lib/data/server.test.ts`), which mocks the server, still quotes sign-in's old over-the-limit message; changing it is the frontend owner's.
- `GET /api/setup`, which tells the web app whether to offer sign-up, comes with the setup endpoint in the next branch.
- An Admin can't turn sign-up off from the app yet: `wp/WP-ID-02-signup-switch`, after the people list.
- Sign-up reveals that an email has an account (`email_taken`), as a lockout does; the budget bounds how fast each address can probe, not how many addresses probe.
- Waiting accounts have no cap: with the endpoint, the per-address budget (30 a minute by default) is the only bound on how fast they are made.
