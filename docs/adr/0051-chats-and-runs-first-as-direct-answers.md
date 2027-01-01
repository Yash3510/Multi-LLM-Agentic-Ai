---
title: "Chats and runs, first as direct answers"
type: adr
status: planned
owner: R1
updated: 2027-01-02
covers: []
tags: [4ce, adr]
number: 51
decision_status: proposed
superseded_by: null
---

# ADR-0051: Chats and runs, first as direct answers

**Nothing in this record is built.** It says how the backend is to build the chat routes the frontend owner proposed, and where it would change that proposal.

## Context

On 2026-12-27 the frontend owner (R3) proposed the server routes the next screens need: "Routes the next screens need" in [the frontend page](../architecture/frontend.md), on branch `wp/WP-UI-09-ingest-on-server` (commit `47325aac`). It goes chat first, in three steps: a chat answered directly by a model, then a live socket, then the whole run with its sign-off. On 2027-01-02 the project lead accepted that this is the next backend work after the pack loader, with this record first.

At commit `1dac3f62`, which this record starts from, the server has no route for chats or runs, no websocket and no table for either (migrations end at `0012`), its request handlers start no background work, and no endpoint calls a model. The [model gateway](../architecture/models.md#calls) can already stream a chat.

The master plan splits the same ground into work packages: WP-RT-01 (run store, stage contract, durable execution, events; what it depends on, F-07, F-11 and LG-01, is built), WP-RT-02 (the Planner, with the conversation fast path), WP-SO-01 (sign-off) and WP-RT-07 (release and receipt). Its ADR-0013, on durable runs, the stage contract and workflows, is not written.

The proposal fits the [API](../architecture/api.md)'s conventions in most things. It disagrees with the master plan or our own designs in five places, and in a few smaller ones. Each is settled below. Where a point is for the owner to decide, it says "proposed" and names the question.

## Decision

### 1. The first step: a chat answered directly

A person asks, the configured model answers, and the chat is kept. There are no agents, sources, checks or sign-off.

| Method and path | Answer |
| --- | --- |
| `GET /api/chats` | 200 `{"chats"}`: the person's own, the most recently updated first, not paged yet |
| `POST /api/chats` | sends `{"question"}`; 201 `{"chat", "run"}` |
| `GET /api/chats/{id}` | 200 `{"chat", "runs"}`, the runs oldest first |
| `POST /api/chats/{id}/runs` | sends `{"question"}`; 201 with the run |
| `GET /api/runs/{id}?after=` | 200 with the run and its events numbered above `after` |
| `POST /api/runs/{id}/cancel` | 204 |

- **Shapes** are the proposal's. A chat is `id`, `title`, `updated_at` and `outcome`; a run is `id`, `chat_id`, `question`, `asked_at`, `finished` and `events`. The title is the first line of the first question, cut to 100 characters. `outcome` is `direct`, `interrupted` (stopped, or an error) or null while the run is unfinished.
- **Every route takes an approved account,** and each write by cookie takes the CSRF header ([guard](../architecture/api.md#roles-and-the-guard)). A chat is read with its owner in the query's filter, so nothing of another person's is loaded first. Another's chat or run, and one that doesn't exist, are both 404 `chat_not_found` or `run_not_found`.
- **A question** is 1 to 32,000 characters once trimmed, line breaks allowed, no NUL; else 422 `validation_failed`. A chat with an unfinished run takes no new one: 409 `run_in_progress`.
- **Kept, per organisation, under forced row-level security:** `chats` (owner, title, times), `runs` (chat, question, model, times, how it ended, and what points 3 and 6 need) and `run_events` (run, `seq`, time, type, data). `seq` counts from 1 in each run and is unique in it. A partial unique index allows one unfinished run a chat. The app role gets no `DELETE` on any of the three, and no `UPDATE` on events, because ledger entries name runs and chats.
- **No messages are kept apart from these.** A question and its answer are a run's `question` and its `delta`s joined.
- **The code** is a `core/runtime` package (the master plan's place for the run store) for the store and the runner, and the routes in `apps/server`.
- **The model** is the one a new setting, `FOURCE_CHAT_MODEL`, names. Without it both `POST`s answer 503 `model_unsupported` and keep nothing. Each call asks for at most 2,048 tokens, with thinking off; only answer text is kept or sent.
- **Earlier turns** go with the question: each earlier run of the chat that ended `done` or `stopped` with some text, as its question and its answer. Nothing is trimmed, so a chat too long for the model ends with `model_context_exceeded`.
- **Events** are `delta` (`text`; the pieces are gathered, at most one event each 250 ms), `direct` (`model`, `seconds`, and `finish`: `stop`, `length` or `other`), `done`, `stopped` and `error` (`code`, `message`, and `advice` where there is some). An answered run writes `direct`, then `done`.
- **The end is one transaction:** the last events, the run's end and the gateway's `model.call` entry. That entry gets the run's id in its `run` field, which [`append`](../../core/ledger/src/fource/ledger/store.py) takes and the gateway doesn't pass yet.

The later steps build on the same tables:

| The proposal's step | Work package | Adds |
| --- | --- | --- |
| 1, above | WP-RT-01, the run store and events only | chats, runs, events and direct answers |
| 2, the live socket | WP-RT-01's events ([ADR-0035](0035-frontend-foundations.md) §3) | the socket, replaying from the run store |
| 3, the whole run | the rest of WP-RT-01, WP-RT-02 to WP-RT-06, WP-SO-01, WP-RT-07 | stages, the Planner, sign-off and the approval queue, the receipt |

## Status

Proposed on 2027-01-02. The project lead has accepted that this work comes next, with this record first; the decisions above are not accepted yet. To be accepted by R1, with the questions answered, and by the frontend owner (R3) for the changes to the contract.
