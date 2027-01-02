---
title: "Chats and runs: a model call names the run it was made for"
type: log
status: implemented
owner: R1
updated: 2027-01-03
date: 2027-01-03
branch: wp/WP-RT-01-gateway-run
pr: null
work_package: "WP-RT-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Chats and runs: a model call names the run it was made for

## What changed

- **`Gateway.stream` and `Gateway.complete` take an optional `run`,** and the call's `model.call` entry names it in its `run` field. Without `run` the field is null. The refs and hashes are the same either way. `embed` takes no run.
- **A new reason, `no_chat_model`,** of `model_unsupported` (503), with the message "No chat model is set: set FOURCE_CHAT_MODEL."
- **Two tests pin how a cancelled stream is recorded.** Cancelled inside its block, it is recorded as `stopped`, with the hash of the text given so far. When the cancellation leaves the block, nothing is recorded. In both the request is closed.
- **Docs:** the [model gateway page](../../../architecture/models.md#calls), the package's README, which also says how to stop a stream and still have it recorded, and the [ledger page](../../../architecture/ledger.md#entries).

No caller passes a run yet, and nothing raises `no_chat_model` yet. No route, table or setting is added here.

## Why

WP-RT-01, chat step 1, the second of its eighteen backend branches. It is stacked on [`wp/WP-RT-01-route-walk`](2027-01-03-wp-wp-rt-01-route-walk.md) (`70591daa`). The design (`rt01-design.md`) and the plan (`rt01-plan.md`, section 4 for this branch) are kept outside the repository.

It builds the design's decisions D7 (the gateway's `run` argument), D10 (the two ways a stream is stopped) and D13 (the reason), and carries out what [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md) asks of the gateway: in point 1, the run's id in `model.call` and the reason for a missing chat model; in point 2, that text stopped by a person is recorded only when the read ends inside the stream block, which a test had to show both ways. Of the owner's answers of 2027-01-02 it carries out the second half of question 4, `model.call` carries the run's id. It relies on none of the design's defaults.

The project lead accepted ADR-0051 as a whole and approved the plan on 2027-01-02. Building the backend before R3 accepts the record is settled (the design's owner decisions, from the project lead's record and ADR-0051's Context). The web side is R3's, built from the written brief (the design's first question, answered).

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/gateway.py` | `run` on `stream` and `complete`, passed on to the ledger's `append` |
| `core/models/src/fource/models/errors.py` | the reason `no_chat_model` and its message |
| `core/models/tests/test_chat.py` | three tests: the run in `model.call`, and a stream cancelled inside and out of its block |
| `core/models/tests/test_errors.py` | one test: the reason's code, status and message |
| `core/models/README.md`, `docs/architecture/models.md` | the `run` argument, the entry's field, the reason |
| `docs/architecture/ledger.md` | a call made for a run has its id in `run` |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

**Test first:**

| Test commit | Before its code | Code commit |
| --- | --- | --- |
| `7d0b78d8` | 1 failed: `TypeError: Gateway.stream() got an unexpected keyword argument 'run'` | `216a25ef`, passes after |
| `535a74b9` | none failed: both new tests passed at once, since they pin how the gateway already behaves | none |
| `7ddac2c1` | 1 failed: `KeyError: 'no_chat_model'` | `00e7fdc9`, passes after |

**Broken on purpose,** not committed, each restored. While building:

- `_record` passed no run to the ledger: `test_a_call_made_for_a_run_names_it_in_model_call` failed (`assert [None, None, None] == [run, run, None]`).
- `stream` alone passed no run: the same test failed (`assert [None, run, None] == [run, run, None]`).
- `stream` recorded in a `finally` around its block: `test_a_cancellation_that_leaves_a_stream_s_block_records_nothing` failed, with SQLAlchemy's `PendingRollbackError` for a plain `finally`, and on an unexpected entry when the record was also shielded from the cancellation.

In the review, again: `stream` wrote another run's id, and the first of those tests failed; `stream` recorded, shielded, on a cancellation that left its block, and the second failed.

While building, `uv run pytest core/models` without the PostgreSQL, Redis, MinIO and model server markers: 308 passed, 9 deselected.

**A review before pushing** read all the changed lines of the six commits it was given and found one small thing: the ledger page did not say that a call made for a run has its id in `run`. `9375d0df` adds that sentence.

**The full check,** on Windows 11 at `13a5beeb`, this branch as it stood on `4bd577d2` before the branch below got its entry, the recipes of `just check` one at a time:

- `lint`: 470 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` exit 0.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1865 passed, 129 deselected in 849 s.
- `web-e2e`: 101 passed in 1.9 min, in one run.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

**The PostgreSQL tests,** at `13a5beeb`, since what the gateway writes to the ledger changes: 67 passed, 1927 deselected in 64 s, in one run.

**After the move** onto the pushed tip of the branch below (`70591daa`), with no conflict, the branch differs from `13a5beeb` only by that branch's entry and its row, so the code is the code that was checked. `lint`, `imports`, `repo-check`, `neutrality`, `docs` and `secrets` were run again at `9375d0df`, each exit 0.

**The stack, simulated with `git merge-tree` on both trunks** at `13a5beeb`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the fifteen pack branches, the chat ADR's, the fix branch, the route walk's (`4bd577d2`) and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as bf6ee717)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as 3c211b17), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `9375d0df` adds only this entry and the log index's row. `tools/docs_check.py --base 70591daa` and `tools/repo_check.py --commits 70591daa..HEAD` pass with this entry; on Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). The push waits for both simulations to end in order again with this entry's commit as the last tip.

**No test called a model:** every call goes to a stand-in server in the test. No model server was started and the live tests were not run.

**Size:** 107 changed lines before this entry, without `uv.lock` (96 added, 11 removed: code 24, tests 64, docs 19). With this entry and its row: 221 (210 added, 11 removed), against the plan's estimate of about 345, which counts the entry.

## Decisions

- [ADR-0051](../../../adr/0051-chats-and-runs-first-as-direct-answers.md), still **proposed:** accepted by the project lead on 2027-01-02, waiting for R3's acceptance of the changes to the web client.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`core/models/README.md`, `docs/architecture/models.md`, `docs/architecture/ledger.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **A stopped answer is not checked for a cut prompt,** and **a thinking block the model's template opened can show** in streamed text (ADR-0051, Consequences). Both were so before this branch.
- **For the branches above:** the first that passes a run removes "No caller passes it yet." from the model gateway page; the one that adds the run store updates the ledger page's "runs and cases come later".
- **One change to the plan's test:** the cancellation that leaves the block comes from a cancel scope cancelled inside the reading loop, not from `anyio.move_on_after`, so the test does not depend on how fast the machine reaches the first piece.
- **One commit the plan did not name:** `9375d0df`, from the review.
- **Seen against the stand-in server only,** and run on Windows only.
