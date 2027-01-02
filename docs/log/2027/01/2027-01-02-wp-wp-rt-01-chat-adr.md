---
title: "Chats and runs: ADR-0051, direct answers first"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-RT-01-chat-adr
pr: null
work_package: "WP-RT-01"
author: Yash3510
areas: [docs]
tags: [4ce, log, adr]
---

# Chats and runs: ADR-0051, direct answers first

## What changed

[ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md) says how the backend is to build the chat routes the frontend owner proposed, and where it changes that proposal. **Nothing in it is built:** this branch changes docs only, with no code, route, table, setting, migration, ledger type or dependency.

What the record decides:

- **The first step** is six routes for a chat answered directly by the model `FOURCE_CHAT_MODEL` names, with no agents, sources, checks or sign-off. Chats, runs and run events are kept per organisation under row-level security, and a run is a task in the API server process.
- **Every question is answered unless a tier 2 or 3 pack is active,** then 409 `direct_answers_off`.
- **Text streamed before an error is removed;** a person's Stop keeps it. A direct answer lost to a restart ends with `run_lost`.
- **Three ledger types,** `run.start`, `run.cancel` and `chat.read`; the gateway's `model.call` entry gets the run's id.
- **The starter and the organisation's Admins read a chat,** and each time an Admin is shown another person's chat, or list of chats, is recorded.
- **Later steps:** the socket is `/api/ws`, a sign-off decision sends back the fingerprint of what it approves, and `forbidden` names a core role.
- **Before the first chat route,** the commits that make the route walk check included routers (`8b55794e`, `12c4ca1e`, `208922e2`) come into the backend's stack.

**The project lead's answers and acceptance, 2027-01-02.** The project lead answered the record's eight questions and accepted it as a whole. Seven answers are the recommended option. The other is the fifth: Admins may read another person's chat too, each read recorded, where the recommendation was the starter only. The record **stays proposed until the frontend owner (R3) accepts the changes it asks of the web client,** listed in [its table](../../../adr/0051-chats-and-runs-first-as-direct-answers.md#changes-to-the-proposed-routes-and-the-web-client).

## Why

WP-RT-01, stacked on [`wp/WP-PK-02-activation-route`](2027-01-02-wp-wp-pk-02-activation-route.md) (`4966eb60`), the pack loader's fifteenth branch. On 2027-01-02 the project lead accepted that the chat routes are the next backend work after the pack loader, with this record first.

The record was written on `1dac3f62`, the eleventh pack branch's tip at the time, and rebased onto `4966eb60` with no conflict. Its statements about the server name `1dac3f62`. The pack branches since add no chat route or table, and the route walk still skips every route that isn't an `APIRoute`.

## Files

| Path | Change |
| --- | --- |
| `docs/adr/0051-chats-and-runs-first-as-direct-answers.md` | new: the record |
| `docs/adr/README.md` | its row |
| `docs/architecture/api.md` | a link to it in the Decisions paragraph |
| `docs/state.md` | the chat routes next after the pack loader; ADR-0019 and ADR-0051 in the list of proposed records, 23 to 25 |
| `docs/log/README.md`, this entry | what changed |

ADR-0019 is proposed and had been missing from that list.

## How it was written, reviewed and fixed

| Round | Written | Review | Fixed |
| --- | --- | --- | --- |
| 1, the record | `397650a3` to `b3c54810` (8 commits) | read all 227 changed lines and the cited places: no important finding, ten small ones | nine in `edf017b6` to `96d7f43a`; the tenth was this missing entry |
| 2, the owner's five answers and the Admin's recorded read | `c0fb3e58` to `be51d411` (7 commits) | read the 106 changed lines and the whole record: one important finding and three small ones | all four in `2d5ca45f` to `b8a4e937` |
| 3, the last three answers and the acceptance | `a326814d`, `1bde0a3a` | no separate review when written; both diffs were read before pushing, and match the answers | nothing to fix |

- **Round 1's fixes:** barring tier 2 is said to be a reading of the master plan, with the tier 3 bar alone as an option; the route walk needs three commits, not two; the proposal has four steps; these routes replace the WP-UI-05 endpoint list; a missing chat model has a reason of its own, `no_chat_model`; `run.start`'s hash of the question is keyed; the gateway's `stream` and `complete` need a `run` argument; and after a crash the lost run's chat is held for up to 60 seconds.
- **Round 2's fixes:** the important one was that point 7.4 read as if the owner had already chosen the parts still waiting for approval. The others: the two statements of the `?user=` rule disagreed, an empty list of another's chats could be read as unrecorded, and the socket was given an HTTP status.

## How it was verified

The recipes of `just check`, one at a time, on Windows 11 at `1bde0a3a`, the record's last commit:

- `lint`: 468 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked.
- `test`: 1856 passed, 127 deselected in 1109 s.
- `web-e2e`: 101 passed in 3.1 min.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- The PostgreSQL, Redis and MinIO tests were not run: this branch changes no code.

What the record says about existing code comes from reading it, in the reviews above; none of it was run for this branch.

**The stack, simulated with `git merge-tree` on both trunks** at `1bde0a3a`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the fifteen pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 55c3df7f)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 5e723d44), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `1bde0a3a` adds only this entry and the log index's row. `tools/docs_check.py --base 4966eb60` and `tools/repo_check.py --commits 4966eb60..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 282 changed lines before this entry, without `uv.lock` (278 added, 4 removed), all docs.

## Decisions

- [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md), **written here, proposed:** accepted by the project lead (R1) on 2027-01-02, waiting for the frontend owner (R3).
- It changes the socket's path in [ADR-0035](../../../adr/0035-frontend-foundations.md) section 2, which is still proposed, and adds the `run` field to the `model.call` entry of [ADR-0045](../../../adr/0045-model-gateway.md). Its three new ledger types are the ones [ADR-0039](../../../adr/0039-every-action-writes-a-ledger-entry.md) point 6 asks a record for.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

Licences: no dependency is added.

## Docs updated

`docs/adr/0051-chats-and-runs-first-as-direct-answers.md`, `docs/adr/README.md`, `docs/architecture/api.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing of the record is built.** Next is to plan the first step's backend branches from it, and to build them after the pack loader's branches are pushed.
- **The frontend owner has to accept the contract changes;** the record is marked accepted then.
- **The route walk checks none of the app's included routes on this stack** (read in `test_guard.py` and in FastAPI's source, not run), so what the API page and ADR-0048 point 6 say of it does not hold until the three commits above are in.
- **A test has to show** that a cancellation leaving the gateway's stream block records no `model.call`, and that a Stop ending the read inside it records one; the record has this from reading `gateway.py`.
- **ADR-0013,** on durable runs, is not written, and agent runs wait for it.
