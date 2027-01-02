---
title: "Chats and runs: the route walk reads every route"
type: log
status: implemented
owner: R1
updated: 2027-01-03
date: 2027-01-03
branch: wp/WP-RT-01-route-walk
pr: null
work_package: "WP-RT-01"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, security, testing]
---

# Chats and runs: the route walk reads every route

## What changed

- **The test that walks the app's routes now checks all of them.** It skipped every route added with `include_router`, which is all of the app's, so it checked none. It now reads each route as FastAPI serves it, lists a WebSocket or a mounted app by its kind, and also fails if the session or sign-out route asks for an approved account.
- **The wording of the approval check is corrected:** of the signed-in endpoints, a waiting account may only read its own session and sign out. The `approved()` docstring and the identity page also name `requires_any`.
- **Docs:** the [API page](../../../architecture/api.md#roles-and-the-guard) says how the walk reads routes, and [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md) point 7.5 says its commits are in.

No chat route, table or package is added here, and no server behaviour changes.

## Why

WP-RT-01, chat step 1, the first of its eighteen backend branches. It is stacked on [`fix/WP-PK-02-nul-pack-id`](2027-01-03-fix-wp-pk-02-nul-pack-id.md) (`ec7f6a8f`), which sits on [the chat ADR's branch](2027-01-02-wp-wp-rt-01-chat-adr.md). The design (`rt01-design.md`) and the plan (`rt01-plan.md`, section 3 for this branch) are kept outside the repository. It builds the design's decision D16 and carries out ADR-0051 point 7.5: the walk must check the new routes, so it comes in before the first of them.

The project lead accepted ADR-0051 as a whole and approved the plan on 2027-01-02. This branch carries out none of the eight answers of that day itself, and relies on none of the design's defaults. Building the backend before R3 accepts the record is settled (the design's owner decisions, from the project lead's record and ADR-0051's Context). The web side is R3's, built from the written brief (the design's first question, answered).

**Two merges bring the pushed commits,** so that no published history is rewritten or copied. The precedent is `dcc4bcc4`, which merged one branch's review fixes into a pushed upper branch the same way. Neither merge had a conflict.

| Merge | Brings | From |
| --- | --- | --- |
| `77cafc6a` | `8b55794e`, `12c4ca1e` (the walk) and `ee17e6cd` (their entry) | `wp/WP-ID-02-role-guard` |
| `9b10ea30` | `208922e2` (the wording) and `22fbf520` (its entry) | `wp/WP-ID-02-people-list` |

## Files

| Path | Change |
| --- | --- |
| `apps/server/tests/test_guard.py` | by the first merge: the walk over every route and four tests, beside the `requires_any` test the stack already had |
| `apps/server/src/fource/server/deps.py` | the `approved()` docstring |
| `docs/architecture/api.md`, `identity.md` | the sentence on the walk; which endpoints need an approved account |
| `docs/adr/0051-chats-and-runs-first-as-direct-answers.md`, `docs/adr/README.md` | point 7.5; the index's date |
| `docs/log/2026/12/2026-12-25-wp-wp-id-02-role-guard.md`, `2026-12-25-wp-wp-id-02-people-list.md` | by the merges: those branches' later entry text |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

**No test commit of its own:** the branch is two merges and docs, which are not written test first. The walk's tests came with the merged commits.

**Broken on purpose,** not committed, once while building and again in the review: `GET /api/packs` took `SignedIn` in place of `Approved`. `test_guard.py` gave 5 failed, 6 passed, and `test_every_route_needs_an_approved_account_unless_it_is_listed` failed with `assert [('GET', '/api/packs')] == []`. Restored, 11 passed.

**A review before pushing** read all 115 changed lines and both merges and found nothing. A temporary probe, since removed, listed what the walk reads on the app: all 21 API routes, the collection and pack routes among them, and `/api/openapi.json`, which it passes over as a document.

While building, `uv run pytest apps/server` without the PostgreSQL, Redis, MinIO and model server markers: 366 passed, 67 deselected.

**The full check,** on Windows 11 at `4bd577d2`, the recipes of `just check` one at a time:

- `lint`: 470 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` exit 0.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1861 passed, 129 deselected in 740 s.
- `web-e2e`: 101 passed in 3.6 min, in one run, the laptop on mains.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

**Before pushing,** the branch did not need to move: the branch below it was already its base, so the code is the code that was checked. `lint`, `imports`, `repo-check`, `neutrality`, `docs` and `secrets` were run again at `4bd577d2`, each exit 0.

**Not run:** the PostgreSQL tests, since the branch merges tests of the guard only and changes no database code; the Redis and MinIO tests, for the same reason.

**The stack, simulated with `git merge-tree` on both trunks** at `4bd577d2`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the fifteen pack branches, the chat ADR's, the fix branch and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 0aab1666)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 3e7a9581), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `4bd577d2` adds only this entry and the log index's row. `tools/docs_check.py --base ec7f6a8f` and `tools/repo_check.py --commits ec7f6a8f..HEAD` pass with this entry; on Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). The push waits for both simulations to end in order again with this entry's commit as the last tip. **No test called a model,** no model server was started and the live tests were not run.

**Size:** 115 changed lines before this entry, without `uv.lock` (96 added, 19 removed: code 7, a docstring; tests 76; docs 32). With this entry and its row: 217 (198 added, 19 removed), against the plan's estimate of about 245, which counts the entry.

## Decisions

- [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md), still **proposed:** accepted by the project lead on 2027-01-02, waiting for R3's acceptance of the changes to the web client.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/api.md`, `docs/architecture/identity.md`, `docs/adr/0051-chats-and-runs-first-as-direct-answers.md`, `docs/adr/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **A socket is only listed by the walk,** to be checked by hand. Its guard comes with the socket step (ADR-0051 point 7.5).
- **One commit the plan did not name:** `4bd577d2`, the record index's date, which the docs check asked for once point 7.5 changed.
- **The web app still uses stand-in chats** until R3's branch, built from the brief, connects them.
- **Run on Windows only.**
