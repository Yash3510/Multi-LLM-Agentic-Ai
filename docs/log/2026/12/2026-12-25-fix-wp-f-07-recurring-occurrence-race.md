---
title: "core/jobs: why the two-worker recurring test fails now and then"
type: log
status: implemented
owner: R1
updated: 2026-12-25
date: 2026-12-25
branch: fix/WP-F-07-recurring-occurrence-race
pr: null
work_package: WP-F-07
author: Yash3510
areas: [docs]
tags: [4ce, log, runtime, testing]
---

# core/jobs: why the two-worker recurring test fails now and then

## What changed

Nothing in the code or the tests. This entry records why `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres` in `apps/server/tests/test_postgres.py` fails now and then on PostgreSQL, the evidence, the correction proposed for the test, and the owner's decision to keep the test as it is for now.

## Why

The test failed twice on Windows 11 against a local PostgreSQL 18.6 during the accounts work, on 2026-12-23 at `488124c1` and on 2026-12-25 at `8fb17437`, both times at its last assertion with `assert ['done', 'queued'] == ['done']`, and passed when run again. At both commits the test and `core/jobs` are as they are on `4ce-core`, so the cause lies in one of the two.

**The cause is the test, not the queue.** The worker does what [ADR-0040](../../../adr/0040-job-queue-on-postgresql.md) point 7 says: it "keeps one queued in each organisation, due one interval after the last one finished". The test starts two workers' passes together, then expects exactly one job in each organisation, and that one done. That holds only if both workers start their pass before either has run the occurrence, and nothing in the test makes that so. When one worker's first connection opens about 100 ms after the other's, the other worker has already queued and run both organisations' occurrences (its whole pass takes about 50 ms here). The late worker's first step then finds the occurrence finished and queues the next one, due an hour after it finished, as any later pass does. Nothing runs twice and no interval is queued twice. That next occurrence is what `core/jobs/tests/test_worker.py:179` expects on SQLite after a second pass ("the next ones wait an hour"), and what the after-downtime test expects on PostgreSQL ("A looked after B, so it queued 13:00").

**The extra job is always the next interval's.** A job queued as due now would be taken by the run loop of the worker that queued it, which comes after its keep step, and `ran` would then list that organisation twice; in both failures `ran` was right. A job due later comes only from "one interval after the last one finished".

**Why on this PC:** two connections opened at once to the local PostgreSQL sometimes finish more than 100 ms apart (below). How often the test fails on CI's Linux runner is unverified.

## Files

| Path | Change |
| --- | --- |
| `docs/log/2026/12/2026-12-25-fix-wp-f-07-recurring-occurrence-race.md` | this entry |
| `docs/log/README.md` | this entry's row |

## How it was verified

On Windows 11 against a local PostgreSQL 18.6, on this branch at `3536a078` (`origin/4ce-core`), one PostgreSQL run at a time, with `pytest -m postgres` as `just test-postgres` runs it, plus a selector event loop, which psycopg's async mode needs on Windows. The repeated runs used a throwaway test module, kept outside the repository with its reports (`diag-1` to `diag-4`). Each round empties the `jobs` table and opens a new `Database`, so the workers start on a cold connection pool, as the test's do.

- **`diag-1`, the test's scenario 300 times, each worker's steps timed:** 97 of 300 rounds left an extra job, and each one sampled (40 of 40) was queued at exactly the done job's `finished_at` plus 1 h. In round 4, worker b had run both organisations' occurrences 57 ms in; worker a's first step began at 143 ms and queued the next hour's in both.
- **`diag-2`, the test's own body, unchanged, 300 times:** 77 of 300 failed, all at the last assertion, every extra job due at `finished_at` plus 1 h. In every failing round the two workers' first organisation listings, where each opens its first connection, returned 73 to 126 ms apart (median 102 ms); in every passing round at most 14.4 ms apart (median 0.8 ms). These loops fail far more often than the full PostgreSQL runs did.
- **`diag-3`, the same with the pool's two connections opened before the workers start:** 0 of 300 failed. Two psycopg connections opened at once, 300 times, finished more than 50 ms apart in 60 pairs (up to 121 ms; median gap 1.6 ms, one connection 31 to 36 ms).
- **The proposed correction (below), uncommitted, with `-k two_workers_leave_one_recurring`:** with the old assertion, the new `one-after-the-other` case failed 3 runs of 3 with the message seen twice, `['done', 'queued'] == ['done']`, and `at-once` passed. With the corrected assertion both cases passed. The corrected `at-once` case 300 times (`diag-4`): 0 failed, and in 66 rounds the late worker queued the next interval's job, which the corrected assertion accepts.
- **The corrected test against broken code:** with `_keep_queued` changed on purpose to queue every occurrence as due now, both cases failed, each organisation's occurrence having run twice. `core/jobs` was then restored (`git diff` empty) and the test change dropped.

Then `just check` at `97cc8cd4`, the commit that adds this entry, one recipe at a time, on Windows 11:

- `lint`: 278 files already formatted, ruff clean, pyright 0 errors. `imports`: 14 contracts kept, 0 broken. `repo-check`, `neutrality`, `licences` (79 components, 114 files scanned, 5 bundled services) and `secrets` pass. `docs` passes, and so does `tools/docs_check.py --base origin/4ce-core`, the rules CI applies to a branch.
- `test`: 808 passed, 97 deselected (the PostgreSQL, Redis and MinIO tests), in 2 min 32 s.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server), with the web packages linked into this worktree.
- `web-lint` and `web-test` were not run: in a worktree ESLint follows the linked `node_modules` and hangs. This branch changes nothing in `apps/web/` or `tools/`.
- The PostgreSQL tests were not run again at `97cc8cd4`, which changes only docs; the runs above are on the same code.

The commit after `97cc8cd4` adds only these results to this entry; at the tip, `tools/docs_check.py --base origin/4ce-core` passes.

## Decisions

- **The test stays as it is, by the owner's decision.** Its last assertion looks wrong, so under AGENTS.md section 6 it went to a human rather than being changed here. On 2026-12-25 the owner decided to record the cause and the evidence only: the test and its assertion are unchanged, and the correction below is not committed.
- **`core/jobs` is unchanged:** it does what ADR-0040 point 7 and its README say.
- **Rejected: opening the pool's connections before the workers start.** It took the loop from 77 failures in 300 to none, but it orders nothing: anything else that delays one worker's first step past the other's pass, such as a busy machine, brings the failure back, and the assertion would still demand an order nothing guarantees.

**The proposed correction,** for the owner to take up or drop: run the test both ways, the two passes started together and one after the other, and check what its first commit (`7df0d962`) says it checks, "exactly one occurrence per organisation for the interval": one done job, and besides it at most the next occurrence, still queued and due exactly one interval after the done one finished. Started one after the other, the test fails every time with the old assertion, which is the failure seen twice; with the new one it passes, and it still fails when the worker runs an occurrence twice (above). The diff against `apps/server/tests/test_postgres.py` at `3536a078`:

```diff
diff --git a/apps/server/tests/test_postgres.py b/apps/server/tests/test_postgres.py
index f4555739..a43c4204 100644
--- a/apps/server/tests/test_postgres.py
+++ b/apps/server/tests/test_postgres.py
@@ -717,11 +717,17 @@ async def test_the_app_role_cannot_add_or_change_another_organisations_jobs(
     assert states == ["queued"]
 
 
+@pytest.mark.parametrize("at_once", [True, False], ids=["at-once", "one-after-the-other"])
 async def test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres(
     postgres: tuple[str, str],
     orgs: tuple[uuid.UUID, uuid.UUID],
     caplog: pytest.LogCaptureFixture,
+    at_once: bool,
 ) -> None:
+    """Two workers' passes, started together or one after the other: either way each
+    organisation's occurrence for the interval runs once. A pass that starts after the other
+    has run it queues the next one, due an interval after it finished, as any later pass does;
+    a first connection that opens slowly is enough to stagger passes started together."""
     caplog.set_level(logging.WARNING)
     ran: list[uuid.UUID] = []
 
@@ -732,7 +738,11 @@ async def test_two_workers_leave_one_recurring_occurrence_per_organisation_on_po
     database = Database(postgres[1])
     try:
         workers = [Worker(database, {"test.work": Handler(note)}, recurring=[hourly]) for _ in "ab"]
-        await asyncio.gather(*(worker.run_once() for worker in workers))
+        if at_once:
+            await asyncio.gather(*(worker.run_once() for worker in workers))
+        else:
+            for worker in workers:
+                await worker.run_once()
     finally:
         await database.dispose()
     assert sorted(ran) == sorted(orgs)  # each organisation's occurrence ran exactly once
@@ -741,8 +751,15 @@ async def test_two_workers_leave_one_recurring_occurrence_per_organisation_on_po
     with connect(postgres[1]) as connection:
         for org_id in orgs:
             set_org(connection, org_id)
-            states = connection.execute(text("SELECT state FROM jobs ORDER BY state")).scalars()
-            assert list(states) == ["done"]  # no second occurrence for this interval
+            rows = connection.execute(
+                text("SELECT state, run_at, finished_at FROM jobs ORDER BY run_at")
+            ).all()
+            assert rows[0].state == "done"
+            # No second occurrence for this interval: at most the next one, still waiting.
+            assert [(row.state, row.run_at) for row in rows[1:]] in (
+                [],
+                [("queued", rows[0].finished_at + hourly.every)],
+            )
 
 
 class HandClock:
```

## Docs updated

`docs/log/README.md` (this entry's row). Nothing under a page's `covers` changed.

## Known limits and follow-ups

No issue is open for this; it waits for the owner's word, as the earlier entries' follow-ups do.

- **Known flaky:** `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres` still fails now and then on PostgreSQL with `['done', 'queued'] == ['done']`. If the queued job is due one interval after the done one finished, it is this limit, not a second occurrence. The correction above would end it.
