---
title: "core/jobs: the two-worker recurring test no longer depends on timing"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-25
branch: fix/WP-F-07-recurring-occurrence-race
pr: null
work_package: WP-F-07
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, runtime, testing]
---

# core/jobs: the two-worker recurring test no longer depends on timing

## What changed

`test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres` in `apps/server/tests/test_postgres.py` failed now and then on PostgreSQL. Each worker's insert of an organisation's occurrence now waits until the other worker has looked for a pending one too. A per-organisation `asyncio.Barrier(2)` wraps `enqueue`, monkeypatched into `fource.jobs.worker` as the after-downtime test already does, with a 10 s limit so that a wrong assumption fails the test instead of hanging it. The test's assertions are unchanged, and so is `core/jobs`. [`docs/state.md`](../../../state.md) lists the failure among the known limits, with this branch. This entry records the cause, the evidence and the owner's two decisions.

## Why

The test failed twice on Windows 11 against a local PostgreSQL 18.6 during the accounts work, on 2026-12-23 at `488124c1` and on 2026-12-25 at `8fb17437`, both times at its last assertion with `assert ['done', 'queued'] == ['done']`, and passed when run again. At both commits the test and `core/jobs` are as they are on `4ce-core`, so the cause lies in one of the two.

**The cause is the test, not the queue.** The worker does what [ADR-0040](../../../adr/0040-job-queue-on-postgresql.md) point 7 says: it "keeps one queued in each organisation, due one interval after the last one finished". The test starts two workers' passes together, then expects exactly one job in each organisation, and that one done. That holds only if both workers start their pass before either has run the occurrence, and nothing in the test made that so. When one worker's first connection opens about 100 ms after the other's, the other worker has already queued and run both organisations' occurrences (its whole pass takes about 50 ms here). The late worker's first step then finds the occurrence finished and queues the next one, due an hour after it finished, as any later pass does. Nothing runs twice and no interval is queued twice. That next occurrence is what `core/jobs/tests/test_worker.py:179` expects on SQLite after a second pass ("the next ones wait an hour"), and what the after-downtime test expects on PostgreSQL ("A looked after B, so it queued 13:00").

**The extra job is always the next interval's.** A job queued as due now would be taken by the run loop of the worker that queued it, which comes after its keep step, and `ran` would then list that organisation twice; in both failures `ran` was right. A job due later comes only from "one interval after the last one finished".

**Why on this PC:** two connections opened at once to the local PostgreSQL sometimes finish more than 100 ms apart (below).

**What the test now waits for.** Its own comment names the race it is about: both workers find nothing pending, both try to queue the occurrence, and "the loser of the race must leave quietly". A late first connection was enough to skip that order. The test now waits until both workers have looked, so the race happens on every run, and the assertion, which holds only when both workers look before either runs the occurrence, stays as strict as it was.

## Files

| Path | Change |
| --- | --- |
| `apps/server/tests/test_postgres.py` | the two-worker recurring test waits until both workers have looked |
| `docs/state.md` | the failing test among the known limits, with this branch |
| `docs/log/2026/12/2026-12-25-fix-wp-f-07-recurring-occurrence-race.md` | this entry |
| `docs/log/README.md` | this entry's row |

## How it was verified

### 2026-12-25: the cause

On Windows 11 against a local PostgreSQL 18.6, on this branch at `3536a078` (`origin/4ce-core`), one PostgreSQL run at a time, with `pytest -m postgres` as `just test-postgres` runs it, plus a selector event loop, which psycopg's async mode needs on Windows. The repeated runs used a throwaway test module, kept outside the repository with its reports (`diag-1` to `diag-4`). Each round empties the `jobs` table and opens a new `Database`, so the workers start on a cold connection pool, as the test's do.

- **`diag-1`, the test's scenario 300 times, each worker's steps timed:** 97 of 300 rounds left an extra job, and each one sampled (40 of 40) was queued at exactly the done job's `finished_at` plus 1 h. In round 4, worker b had run both organisations' occurrences 57 ms in; worker a's first step began at 143 ms and queued the next hour's in both.
- **`diag-2`, the test's own body, unchanged, 300 times:** 77 of 300 failed, all at the last assertion, every extra job due at `finished_at` plus 1 h. In every failing round the two workers' first organisation listings, where each opens its first connection, returned 73 to 126 ms apart (median 102 ms); in every passing round at most 14.4 ms apart (median 0.8 ms). These loops fail far more often than the full PostgreSQL runs did.
- **`diag-3`, the same with the pool's two connections opened before the workers start:** 0 of 300 failed. Two psycopg connections opened at once, 300 times, finished more than 50 ms apart in 60 pairs (up to 121 ms; median gap 1.6 ms, one connection 31 to 36 ms).
- **The correction proposed that day (under Decisions), uncommitted, with `-k two_workers_leave_one_recurring`:** with the old assertion, its new `one-after-the-other` case failed 3 runs of 3 with the message seen twice, `['done', 'queued'] == ['done']`, and `at-once` passed. With the corrected assertion both cases passed. The corrected `at-once` case 300 times (`diag-4`): 0 failed, and in 66 rounds the late worker queued the next interval's job, which the corrected assertion accepts.
- **That correction against broken code:** with `_keep_queued` changed on purpose to queue every occurrence as due now, both cases failed, each organisation's occurrence having run twice. `core/jobs` was then restored (`git diff` empty) and the test change dropped.

Then `just check` at `97cc8cd4`, one recipe at a time:

- `lint`: 278 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `licences` (79 components, 114 files scanned, 5 bundled services) and `secrets` pass. `docs` passes, and so does `tools/docs_check.py --base origin/4ce-core`, the rules CI applies to a branch.
- `test`: 808 passed, 97 deselected (the PostgreSQL, Redis and MinIO tests), in 2 min 32 s.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server), with the web packages linked into that worktree.
- `web-lint` and `web-test` were not run: in a worktree ESLint followed the linked `node_modules` and hung.

### 2026-12-26: the test waits until both workers have looked

On the same PC and server, through the same runner, on `3536a078` with the test change not yet committed (the lines `dd50fbf9` commits). A throwaway module, kept outside the repository with its reports, ran the test's scenario in rounds, each on an emptied `jobs` table and a cold connection pool, alternating the test as it was with the new one in one process:

- **Idle, 150 rounds each:** as it was, 39 failed, each with the extra job due exactly at the done job's `finished_at` plus 1 h, the two workers' first queries having returned 79 to 127 ms apart; the new test, 0 failed, with first queries up to 122 ms apart.
- **Under load, 150 rounds each:** 14 CPU-bound processes and the non-PostgreSQL suite in a loop, all at below-normal priority, CPU at 52 to 97 %. As it was, 43 failed, all with the next interval's job; the new test, 0 failed (first queries up to 126 ms apart).
- **Against broken code:** with `enqueue`'s `ON CONFLICT DO NOTHING` taken out on purpose, the new test failed 3 runs of 3 at `assert "failed" not in caplog.text` (an `IntegrityError` warning) and 30 rounds of 30; the test as it was would have passed 5 rounds of 30, in which the race never happened. `core/jobs` was then restored (`git diff` empty).
- **Under that load:** `pytest apps/server/tests/test_postgres.py -k two_workers_leave_one -m postgres` 20 times: 20 passed. `pytest -m postgres` twice: 44 passed both times (48 s and 47 s).
- `ruff format --check`, `ruff check` and `pyright` on the test file: clean, 0 errors.

Then at `dd50fbf9`, the commit with the test:

- **`just check`, as one chain:** `lint` (278 files already formatted, ruff clean, pyright 0 errors), `imports` (14 contracts kept, 0 broken), `repo-check`, `neutrality`, `docs`, `licences` (79 components, 114 files scanned, 5 bundled services) and `secrets` pass; `test`: 808 passed, 97 deselected, in 2 min 32 s. In `web-lint`, `eslint .` in `apps/web`, with the packages from a fresh `npm ci` in this worktree (not linked), printed nothing in 30 minutes at one full core and was stopped, which ended the chain. One file alone lints in 7 s.
- **The rest, one step at a time:** `prettier --check .` in `apps/web`: all files formatted. `lint:design`: clean. `check` (svelte-check): 1581 files, 0 errors, 0 warnings, in 17 s. `web-test`: 742 tests in 119 files passed, and the tools' 21 tests in 3 files. `web-e2e`: 101 passed in 1.9 min. This branch changes nothing in `apps/web/` or `tools/`.
- **`pytest -m postgres` ten times while `just check` ran its tests and ESLint,** the kind of load the failure was first seen under: 44 passed each time, in 33 to 44 s.
- `tools/docs_check.py --base origin/4ce-core` with this entry: passes.

## Decisions

- **The test waits for its own premise, by the owner's decision.** Its assertion looked wrong, so under AGENTS.md section 6 it went to a human. On 2026-12-25 the owner decided to record the cause and the evidence only, the test and its assertion unchanged. On 2026-12-26 the owner approved ("Yes, commit it") a change that keeps the assertion and makes the test wait until both workers have looked, which this branch now does.
- **`core/jobs` is unchanged:** it does what ADR-0040 point 7 and its README say.
- **Not taken: widening the assertion,** the correction proposed on 2026-12-25 (its diff is in this entry at `51acf2ab`): run the passes both at once and one after the other, and accept besides the done job the next occurrence, still queued and due exactly one interval after the done one finished. It would have made the test accept more; the barrier leaves what it accepts as it was.
- **Rejected: opening the pool's connections before the workers start.** It took the loop from 77 failures in 300 to none, but it orders nothing: anything else that delays one worker's first step past the other's pass, such as a busy machine, brings the failure back, and the assertion would still demand an order nothing guarantees.

## Docs updated

`docs/state.md` (the failing test among the known limits, with this branch) and `docs/log/README.md` (this entry's row, retitled). Nothing under a page's `covers` changed.

## Known limits and follow-ups

No issue is open for these, as for the earlier entries' follow-ups.

- **One order on purpose:** the test now always takes the order its assertion is about. The other orders have tests of their own: a worker running the occurrence between the other's look and its insert, `test_two_workers_after_downtime_run_a_recurring_job_once_on_postgres`; a later pass queuing the next occurrence, `test_a_recurring_job_runs_once_per_interval_in_each_organisation` on SQLite.
- **Until this branch is merged** the test still fails now and then on `4ce-core`; an extra job due one interval after the done one finished is this, not a second occurrence. How often it failed on CI's Linux runner is unverified.
- **ESLint on the Windows PC these runs used** doesn't finish `eslint .` in `apps/web`: it hung with linked packages on 2026-12-25, and with real ones on 2026-12-26 it printed nothing in 30 minutes, while svelte-check type-checks the app in 17 s. The cause is unknown. CI's `just check` runs ESLint on a Windows runner too (`.github/workflows/ci.yml`); whether it finishes there wasn't checked here.
