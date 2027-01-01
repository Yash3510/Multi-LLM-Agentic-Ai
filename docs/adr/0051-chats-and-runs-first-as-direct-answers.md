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

On 2026-12-27 the frontend owner (R3) proposed the server routes the next screens need: "Routes the next screens need" in [the frontend page](../architecture/frontend.md), on branch `wp/WP-UI-09-ingest-on-server` (commit `47325aac`). It goes chat first, in four steps: a chat answered directly by a model, then a live socket, then the whole run with its sign-off, then people and groups, skills and the other screens. This record covers the first three and decides no route of the fourth. On 2027-01-02 the project lead accepted that this is the next backend work after the pack loader, with this record first.

At commit `1dac3f62`, which this record starts from, the server has no route for chats or runs, no websocket and no table for either (migrations end at `0012`), its request handlers start no background work, and no endpoint calls a model. The [model gateway](../architecture/models.md#calls) can already stream a chat.

The master plan splits the same ground into work packages: WP-RT-01 (run store, stage contract, durable execution, events; what it depends on, F-07, F-11 and LG-01, is built), WP-RT-02 (the Planner, with the conversation fast path), WP-SO-01 (sign-off) and WP-RT-07 (release and receipt). Its ADR-0013, on durable runs, the stage contract and workflows, is not written.

The proposal fits the [API](../architecture/api.md)'s conventions in most things. It disagrees with the master plan or our own designs in five places, and in a few smaller ones. Each is settled below. Where a point was the owner's to decide, it says so and names the question in [the owner's answers](#the-owners-answers-of-2027-01-02). Where a choice is still the owner's, the point says it is proposed and names the question in [still for the owner](#still-for-the-owner).

## Decision

### 1. The first step: a chat answered directly

A person asks, the configured model answers, and the chat is kept. There are no agents, sources, checks or sign-off.

| Method and path | Answer |
| --- | --- |
| `GET /api/chats` | 200 `{"chats", "ledger"}`: the person's own, the most recently updated first, not paged yet; an Admin may ask for another person's with `?user=` (point 7.4) |
| `POST /api/chats` | sends `{"question"}`; 201 `{"chat", "run"}` |
| `GET /api/chats/{id}` | 200 `{"chat", "runs", "ledger"}`, the runs oldest first |
| `POST /api/chats/{id}/runs` | sends `{"question"}`; 201 with the run |
| `GET /api/runs/{id}?after=` | 200 with the run and its events numbered above `after` |
| `POST /api/runs/{id}/cancel` | 204 |

- **Shapes** are the proposal's, with `owner` and `ledger` added for point 7.4. A chat is `id`, `title`, `updated_at`, `outcome` and `owner`; a run is `id`, `chat_id`, `question`, `asked_at`, `finished` and `events`. The title is the first line of the first question, cut to 100 characters. `outcome` is `direct`, `interrupted` (stopped, or an error) or null while the run is unfinished.
- **Every route takes an approved account,** and each write by cookie takes the CSRF header ([guard](../architecture/api.md#roles-and-the-guard)). A chat is read with its starter in the query's filter, so nothing of another person's is loaded first; only the two reads of point 7.4 drop that filter, and only for an Admin. To anyone not let in, another's chat or run, and one that doesn't exist, are both 404 `chat_not_found` or `run_not_found`.
- **A question** is 1 to 32,000 characters once trimmed, line breaks allowed, no NUL; else 422 `validation_failed`. A chat with an unfinished run takes no new one: 409 `run_in_progress`. Trying again after a stop or an error is a new run in the same chat.
- **Kept, per organisation, under forced row-level security:** `chats` (owner, title, times), `runs` (chat, question, model, times, how it ended, and what points 3 and 6 need) and `run_events` (run, `seq`, time, type, data). `seq` counts from 1 in each run and is unique in it. A partial unique index allows one unfinished run a chat. The app role gets no `DELETE` on any of the three, because ledger entries name runs and chats, and no `UPDATE` on events: an event is never rewritten.
- **No messages are kept apart from these.** A question and its answer are a run's `question` and its `delta`s joined.
- **The code** is a `core/runtime` package (the master plan's place for the run store) for the store and the runner, and the routes in `apps/server`.
- **The model** is the one a new setting, `FOURCE_CHAT_MODEL`, names. Without it both `POST`s answer 503 `model_unsupported` and keep nothing. The reason is a new one, `no_chat_model` (`no_chat` already means a model that only embeds), and its fixed message tells an administrator to set `FOURCE_CHAT_MODEL`. Each call asks for at most 2,048 tokens, with thinking off; only answer text is kept or sent.
- **Earlier turns** go with the question: each earlier run of the chat that ended `done` or `stopped` with some text, as its question and its answer. Nothing is trimmed, so a chat too long for the model ends with `model_context_exceeded`.
- **Events** are `delta` (`text`; the pieces are gathered, at most one event each 250 ms), `direct` (`model`, `seconds`, and `finish`: `stop`, `length` or `other`), `done`, `stopped` and `error` (`code`, `message`, and `advice` where there is some). An answered run writes `direct`, then `done`.
- **The end is one transaction:** the last events, the run's end and the gateway's `model.call` entry. That entry gets the run's id in its `run` field, which [`append`](../../core/ledger/src/fource/ledger/store.py) takes and the gateway doesn't pass yet. So its `stream`, and `complete` with it, gain an optional `run` argument. This adds to the entry of [ADR-0045](0045-model-gateway.md) point 7; its hashes and refs stay as they are.

The later steps build on the same tables:

| The proposal's step | Work package | Adds |
| --- | --- | --- |
| 1, above | WP-RT-01, the run store and events only | chats, runs, events and direct answers |
| 2, the live socket | WP-RT-01's events ([ADR-0035](0035-frontend-foundations.md) §3) | the socket, replaying from the run store |
| 3, the whole run | the rest of WP-RT-01, WP-RT-02 to WP-RT-06, WP-SO-01, WP-RT-07 | stages, the Planner, sign-off and the approval queue, the receipt |

### 2. Text written before a stop is kept; before an error it is not

**Context.** The proposal keeps what was written before a run stopped, and takes the answer to be the run's `delta`s joined. The gateway's rule is that streamed text is provisional until the block ends without an error ([ADR-0045](0045-model-gateway.md) point 7, [calls](../architecture/models.md#calls)): on LM Studio, Bionic and generic servers a cut prompt is found only after the answer ([context](../architecture/models.md#context-and-thinking)), and a failed stream writes no `model.call` entry. Text kept from a run that ended in error can be an answer that failed its check, with nothing in the ledger.

**Options.** Keep and show it, as proposed; keep and show it marked as unconfirmed; show it live and take it away on an error; or send the answer only once the call has ended well, with no streaming.

**Decision (the owner chose it on 2027-01-02, question 3).** Show it live and take it away on an error. When a run ends with `error`, no route gives its `delta`s again, the client drops the text it showed, and the next question's history leaves the run out. The rows stay, served to nobody.

After a person's Stop the text is kept and shown: the gateway records such a stream as `stopped`, with the hash of the text given so far. That holds only if the runner ends the read inside the stream block. A cancellation that leaves the block records nothing ([`gateway.py`](../../core/models/src/fource/models/gateway.py), by reading; a test must show both).

**Changes:** the proposed contract. The gateway's rule stands.

### 3. A direct answer runs in the server process; Stop is a flag on the run

**Context.** The proposal's `POST` answers at once and closing the page stops nothing. A job's work and its completion commit together, jobs run at least once, there are no heartbeats and a lease must outlast the longest run ([ADR-0040](0040-job-queue-on-postgresql.md)), while a streamed answer has no time limit as a whole ([ADR-0045](0045-model-gateway.md) point 8). A worker runs one job at a time, so an answer would wait behind an ingest. [Live events](../architecture/live.md#rules-for-code-that-uses-it) have no replay, and without Redis they stay in one process.

**Options.** A task in the server process; a job in the worker; or a third process for runs.

**Decision (the owner chose it on 2027-01-02, question 2).** A task in the server process. The `POST` commits the chat and the run, then starts a task that the server's lifespan owns. The run store is the only source of what was written: a follower reads `GET /api/runs/{id}?after=`.

- **Stop:** `cancel` marks the unfinished run as asked to stop, commits, and signals the task when it is in the same process. The runner also reads its run at least once a second, so a cancel served by another process takes effect too.
- **Before the stream has opened,** the runner abandons the request, and no `model.call` is written. After, it leaves the stream block, so the call is recorded as `stopped`.
- **`cancel` answers 204 at once,** and the `stopped` event follows. On an ended run it answers 204 and changes nothing. A stop that arrives after the model finished changes nothing either.

**Changes:** none to ADR-0040 or live state: a direct answer is not a job. Agent runs are durable stages in the worker, which ADR-0013 is to settle.

### 4. Direct answers only while no tier 2 or 3 pack is active

**Context.** The proposal has every approved account ask anything and be answered by the model alone. The master plan keeps the conversation fast path for tier 1 (§7.11, from the fork's ADR-0008) and bars it for questions about a subject in tier 3 (§4.5); tier 2 needs approval for every deliverable; and its Chat persona sends work requests back into the run. The fork's ADR-0008, which is not in this repository, answered directly only short messages that are social or about the assistant. 4CE has no Planner to tell those from work (WP-RT-02). No pack can be activated yet ([state](../state.md)).

**Options.** Answer every question, always; answer every question while no tier 3 pack is active, the master plan's one explicit bar; answer every question while no tier 2 or 3 pack is active; answer only small talk, by word lists; or build no chat until the Planner exists.

**Decision (the owner chose it on 2027-01-02, question 1).** Answer every question while no tier 2 or 3 pack is active. Barring tier 2 as well reads "kept for tier 1" (§7.11) as "tier 1 only": under tier 2 every deliverable needs approval (§4.5), and a direct answer gets none. This is an interim plain chat, labelled as a direct reply by the `direct` event. While an active pack version has risk tier 2 or 3, both `POST`s answer 409 `direct_answers_off` and keep nothing; earlier chats stay readable. WP-RT-02's Planner replaces this rule with the fast path of §7.11.

Any approved account may ask, which [ADR-0048](0048-managing-accounts.md) leaves to the work that builds an endpoint. Starting a run of the agents (the third step) needs Author, as proposed.

**Changes:** a new refusal in the proposed contract.

### 5. A decision names what it approves

**Context.** The proposed decision sends `{"outcome", "reason"}`. The master plan has each approval record "the fingerprint of exactly what was approved and the review that was shown" (§7.15). A second try between showing and approving would release text the person never saw, and under the two-person rule two people could approve different drafts.

**Options.** As proposed, where the server takes whatever is waiting; send the `seq` of the `sign-off` event; or send a fingerprint of what is under review.

**Decision.** The fingerprint, in the third step. The `sign-off` event carries `fingerprint`, and the decision sends `{"outcome", "reason", "fingerprint"}`. A fingerprint other than the one waiting is 409 `review_changed`, and `approval.decision` records the one decided on. What goes into it is WP-SO-01's to define, with WP-RT-07's release fingerprint.

**Changes:** the proposed event, request and refusals.

### 6. A direct answer lost to a restart ends with error; agent runs resume

**Context.** The proposal ends a run the server lost with `error`, so its chat can be asked again. The master plan says runs are durable and a crash "never loses work", and accepts the runtime only if a run resumes after the worker is killed (§7.11). A direct answer is one model call: a broken stream can't be continued, and the gateway never retries one.

**Options.** End it with `error`; ask the model again unprompted; or leave it unfinished, which blocks its chat.

**Decision.** End it with `error`, for direct answers only. Agent runs resume from the last saved stage (WP-RT-01, ADR-0013).

A runner holds its run under an id of its own and a time 60 seconds ahead, moved on every 10 seconds, and writes only while it still holds the run, as the job queue does with its holder. The server ends a run whose time has passed, at start-up and when the run or its chat is next read, listed or asked in, with code `run_lost`; a clean shutdown ends its own runs the same way. `run_lost` appears only in events.

**Changes:** one new code. The master plan's durability holds for agent runs, not for direct answers, where the person asks again.

### 7. Smaller points

#### 7.1 `forbidden` names a core role

**Context.** The proposal's 403 names in `role` "the higher role an authority rule asks for". On the [API](../architecture/api.md#errors), `role` is a core role ([ADR-0048](0048-managing-accounts.md) point 6), while an authority rule's higher role is one of the pack's, whose core role says who may approve (owner's decision of 2026-12-10, [state](../state.md)).

**Options.** The core role in `role`; a second key for the pack's; or the pack's role in `role`.

**Decision.** The core role in `role`. The message may name the pack's word, and the screen has the gate from the `sign-off` event. **Changes:** the proposal's wording. The API page stands.

#### 7.2 The socket is `/api/ws`

**Context.** The proposal uses `/ws`, which [ADR-0035](0035-frontend-foundations.md) §2 reserves. The API page says every API path starts with `/api`, and the development proxy forwards only `/api` ([ADR-0046](0046-connect-screens-to-the-server-one-at-a-time.md)).

**Options.** Keep `/ws` and change the API page's rule; or `/api/ws`.

**Decision.** `/api/ws`. **Changes:** this amends the path in ADR-0035 §2, which still waits for R1's agreement; no accepted record changes.

#### 7.3 Two ledger types for a run

**Context.** The proposal has starting, stopping and deciding a run each write an entry. A new type needs an ADR ([ADR-0039](0039-every-action-writes-a-ledger-entry.md) point 6). The master plan's Appendix B has `run.start`, `release`, `export`, `approval.request` and `approval.decision`, and none for a stop.

**Options.** `run.start` and `run.cancel`; or `run.start` and a `run.end` that records every ending with its outcome.

**Decision (the owner chose it on 2027-01-02, question 4).**

| Type | Actor | Records | Written |
| --- | --- | --- | --- |
| `run.start` | `user:<asker>` | `run`; refs `chat`, `model`; `inputs_sha256`, a keyed hash of the question | in the transaction that creates the run |
| `run.cancel` | `user:<id>` | `run`; ref `chat` | when a stop is first accepted on an unfinished run |

`run.cancel` records the request, not how the run then ended. A run that ends in error writes no entry of its own. No question or answer text is in any entry. The record's third new type, `chat.read`, is in point 7.4. The sign-off and release types come with the work packages that build them.

The question's hash is keyed, as an unknown email's is ([ADR-0039](0039-every-action-writes-a-ledger-entry.md) point 5): HMAC-SHA256 of the trimmed question, under a key derived from `FOURCE_SECRET_KEY` with a label of its own. A plain hash would let anyone holding the ledger confirm a guessed question. `model.call`'s plain hash of the request already allows that for an answered first question, but not in practice for a follow-up, whose request holds the earlier turns, and not for a failed run, which writes no `model.call`.

#### 7.4 The starter and the organisation's Admins read a chat

**Context.** The proposal lets in the starter, a Reviewer who may decide the run and an Auditor, and leaves Admins to the owner. [Web screens](../architecture/web-screens.md#chatchatid-conversation) also has sharing by policy. On the proposal's branch, People already lists a person's chats to an Admin by title, on stand-in data, each a link to the chat.

**Decision (the owner chose it on 2027-01-02, question 5).** The starter and any Admin of the same organisation may read a chat, and the ledger records each time an Admin is shown another person's. A direct answer has nothing to review, so a Reviewer's and an Auditor's access comes with WP-SO-01.

That answer doesn't cover three things below, which are proposed, for the owner's approval: the entry's name and refs (question 6), which requests write it (question 7) and titles in another person's list (question 8), all [still for the owner](#still-for-the-owner).

**The entry.** It is the third new type (point 7.3 has the other two):

| Type | Actor | Records | Written |
| --- | --- | --- | --- |
| `chat.read` | `user:<the Admin>` | refs `chat` (its id; empty for a list) and `owner` (the id of the person whose it is); no `run`, no hash | in the read's transaction, each time an Admin is shown another person's chat, or list of chats |

As with `pack.install`'s key refs, a ref with nothing to name is empty. No title, question or answer is in the entry.

**Which requests write it.** Two routes show an Admin another person's chats, and no other does:

| Request | An Admin who didn't start it gets | `chat.read` entries |
| --- | --- | --- |
| `GET /api/chats/{id}` | 200, the chat and its runs | one each time |
| `GET /api/chats?user={id}` | 200, that person's chats with their titles | one each time, also for an empty list |
| `GET /api/chats` | their own chats only | none |
| `GET /api/runs/{id}`, with or without `after`, and the socket | 404 `run_not_found`, as anyone else gets; on the socket, a `run_not_found` error for that run | none |
| `POST /api/chats/{id}/runs` and `POST /api/runs/{id}/cancel` | 404: asking and stopping stay the starter's | none |

- A starter's own reads are never recorded, an Admin's of their own chats included, also with `?user=` and their own id.
- A request answered with an error (a refusal, or a chat or person that isn't found) records nothing. Another person's list is recorded even when it is empty.
- The entry is committed before anything is sent. If it can't be written, nothing is shown.
- Both answers carry `ledger`: the entry's number, or null for one's own, as the role change's answer does. A chat also names its `owner` (`id`, `name`), as a collection does.

**Why these two only.** One entry then stands for one opening, and the server keeps nothing to count by. A rule that recorded a run only when read from its start would trust `after`, which the caller chooses. The cost: an Admin can't follow another's answer as it is written, or read a run by its id alone. `GET /api/runs/{id}?after=` answers an Admin who didn't start the run 404, whether or not they opened its chat. An unfinished run shows what it had written when the chat was opened, and seeing more means opening it again, with another entry.

**Who, and where.** Both routes take `Approved`, not `requires(Role.ADMIN)`, because a starter needs no role. The caller's roles are read from the database on that request, before any chat is loaded: the query filters by the starter unless the caller is an Admin, so a removed Admin role applies at once. To anyone else, another's chat stays 404 `chat_not_found`, and `?user=` with another's id is 403 `forbidden` with `role` `Admin`. Reads stay inside the organisation, under row-level security: another organisation's chat is 404 `chat_not_found` to an Admin too, and a `user` who isn't in the organisation is 404 `not_found`. A later route that shows an Admin another person's chat writes the same entry, or stays the starter's.

#### 7.5 The guard on a socket

**Context.** The proposal says `apps/server/tests/test_guard.py` already lists a socket that skips the guard. That is so on the branch it was written on, but not yet here: at `1dac3f62` [the walk](../../apps/server/tests/test_guard.py) skips every route that isn't an `APIRoute`. That also leaves out every route added with `include_router`, which is all of the app's: the pinned FastAPI (0.143.3) keeps an included router as one wrapper that is not an `APIRoute` (read in its source, not run). So the walk checks none of them today. Commit `12c4ca1e` fixes both. It builds on `8b55794e`, and neither is in this stack. The guards in [`deps.py`](../../apps/server/src/fource/server/deps.py) take a `Request`, which a socket route can't use.

**Decision.** Bring `8b55794e`, `12c4ca1e` and `208922e2` into the backend's stack before the first chat route, so that the walk checks the new routes. Until they are in, what the [API](../architecture/api.md#roles-and-the-guard) page and [ADR-0048](0048-managing-accounts.md) point 6 say of the walk, that a new endpoint can't skip the check, does not hold on this stack. The socket step adds a guard for sockets, checks `Origin` against the public host, and while a socket is open re-reads the session, the token's version and the roles at least every 5 seconds, closing with 4401.

## Changes to the proposed routes and the web client

What the frontend owner would adjust, if this record is accepted. Everything else the proposal says of chats and runs stands, in its parts "Chat and runs, first", "The live socket", "What the server must check" and "To settle".

| Where | Change |
| --- | --- |
| The socket | `/api/ws`, not `/ws`. The development proxy turns websocket forwarding on for `/api`, sending the server's own `Origin` |
| Both `POST`s | can also answer 503 `model_unsupported` (no chat model is set) and 409 `direct_answers_off`; the app shows each |
| A question | at most 32,000 characters |
| A run ending in `error` | remove the text streamed for it; read again, it has no `delta`. A stopped run keeps its text |
| `direct` | also carries `finish`; say that the answer was cut when it is `length` |
| `error` | `code` may be `run_lost` |
| Stop | 204 comes first and `stopped` a moment later, so keep following until the run ends |
| `outcome` | `direct`, `interrupted` or null until agent runs exist |
| Who sees a chat | its starter, and any Admin of the organisation, each time recorded (point 7.4). This answers the proposal's open question about Admins. A Reviewer and an Auditor come with WP-SO-01 |
| `GET /api/chats` | an Admin may add `?user=<id>` for one person's chats, which is what People's list of a person's chats reads (`userChats`). Anyone but an Admin gets 403 `forbidden` for another person's id |
| A chat, and the two reads | a chat also names its `owner` (`id`, `name`). `GET /api/chats` and `GET /api/chats/{id}` also answer `ledger`, null for one's own |
| An Admin in another's chat | show whose it is, and that the read was recorded, with the entry's number. No composer and no Stop. Don't follow an unfinished run: the run route answers 404 |
| Links to another's chat | turn SvelteKit's hover preload off on them: the load of `/c/[id]` calls `getChat`, so resting the pointer on a link would record a read. Anything else that runs the load again records another |
| Sign-off (third step) | the `sign-off` event carries `fingerprint`, the decision sends it back, and 409 `review_changed` is a new refusal |
| `forbidden` (third step) | `role` is always a core role |

The run calls can move to the server with the first step, following by `GET` until the socket exists, before the generated client, with shapes written by hand ([ADR-0046](0046-connect-screens-to-the-server-one-at-a-time.md) point 5).

## The owner's answers of 2027-01-02

| Question | Answer | Settles |
| --- | --- | --- |
| 1. Which questions get a direct answer? | Every one unless a tier 2 or 3 pack is active, then 409 `direct_answers_off`, as recommended | point 4 |
| 2. Where does a direct answer run? | A task in the API server process, as recommended. A restart loses an answer in progress (`run_lost`) and the person asks again | points 3 and 6 |
| 3. What happens to text streamed before an error? | It is removed when the run ends in `error`. Only `done`, or a person's Stop, keeps it, as recommended | point 2 |
| 4. Which ledger types record a run? | `run.start` and `run.cancel`, as recommended and as point 7.3 describes them. `model.call` carries the run's id | point 7.3 |
| 5. May an Admin read another person's chat? | Yes, Admins too, with each read written to the ledger. The recommendation had been the starter only | point 7.4 |

## Still for the owner

All three come from point 7.4 and are to be approved with the record.

6. **The read entry's name and refs.** Recommended: `chat.read`, with `chat` and `owner`, and `chat` empty for a list. Others: the same with the name `chat.open`; or a second type, `chat.list`, with `owner` alone, so that no ref is ever empty.
7. **What counts as one read?** Recommended: each response of the chat route or the list route, with the run routes and the socket kept for the starter. Others: every route, one entry for an Admin and a chat in a stretch of time such as 15 minutes, so that an Admin can follow an answer live; or an entry for every request, polls included.
8. **Does another person's list of chats show titles?** Recommended: yes, and showing the list is recorded. Others: no titles and no entry for the list, so only opening a chat is recorded; or no list of another's chats yet, so an Admin needs the chat's id.

## Alternatives considered

The options for each point are with it. For the record as a whole:

| Option | Why not |
| --- | --- |
| Build WP-RT-01 whole before any chat | The home page's Send does nothing until then, and the gateway can already stream a chat |
| A messages table beside the runs | A second copy of the same text, which could disagree with the events |
| The answer as one column on the run, with no events | The socket and agent runs need numbered events (ADR-0035 §3), and a follower would have nothing to resume from |
| Streaming the answer as the `POST`'s response | Closing the page would lose the run, and the run is to go on by itself |

For who reads a chat, and what records it (point 7.4):

| Option | Why not |
| --- | --- |
| Only the starter reads a chat, as first recommended here | The owner chose on 2027-01-02 that Admins may read too, each read recorded |
| An Admin and an Auditor, each read recorded | The owner's answer adds Admins; an Auditor's access comes with WP-SO-01 |
| An entry for every request, each poll of a run included | Until the socket exists the app asks every two seconds, so following a one-minute answer would write about thirty entries, in a ledger that is never pruned |
| An entry when a run is read from its start, none after | The caller chooses `after`, so a run could be read unrecorded |
| One entry for an Admin, a chat and a stretch of time, whatever the route | An Admin could follow an answer live, but the server would keep when it last recorded each pair, and one entry would stand for several openings |
| Another's list without titles, and no entry for it | An Admin would pick a chat by its time and outcome alone |
| Another's list with titles, and no entry for it | A title is the first line of a question, so it is content |

## Consequences

- **The first step is the first endpoint that calls a model.** The sentences on the [API](../architecture/api.md#errors) and [model gateway](../architecture/models.md#errors) pages saying none does are updated with the code, as are the [ledger](../architecture/ledger.md#entries) page's types.
- **It needs** a migration, the `core/runtime` package, `FOURCE_CHAT_MODEL` and the reason `no_chat_model`, an optional `run` argument on the gateway's `stream` and `complete` for `model.call`, and three entry types.
- **It replaces the endpoints proposed in [WP-UI-05, part 1](../architecture/frontend.md#wp-ui-05-part-1-runs-in-the-fake-source-followed-from-the-last-event),** where a new run was answered with its id alone and a decision carried only the outcome. That list is updated when the routes are built.
- **Questions and answers are kept in the database,** per organisation, with no route yet to delete or archive a chat. The ledger holds ids and hashes, no text.
- **An Admin's reads grow the ledger,** by one entry each time another's chat or list is shown, reloads included, with no cap or rate limit, and the ledger is never pruned. Each takes the organisation's ledger lock in turn, and a read whose entry can't be written fails.
- **Known limits:** an Admin can't follow or stop another's answer; the starter isn't told of an Admin's read, which only the ledger shows, and no route serves the ledger yet; whoever can query the database reads with no entry; a restart loses a direct answer; after a crash, the lost run's chat answers 409 `run_in_progress` until the run's hold has passed, at most 60 seconds; a person may have any number of chats running at once; a thinking block the model's template opened can show in a `delta` ([context](../architecture/models.md#context-and-thinking)); and a stopped answer is not checked for a cut prompt.
- **Agent runs** wait for ADR-0013. Moving them to the worker means followers learn of new events across processes, by Redis or by reading the run store.

## Status

Proposed on 2027-01-02. The project lead has accepted that this work comes next, with this record first, and answered its five questions the same day; the record as a whole is not accepted yet. It still needs the project lead's (R1) acceptance of all of it, the name and refs of `chat.read` included ([still for the owner](#still-for-the-owner)), and the frontend owner's (R3) acceptance of the changes to the contract.
