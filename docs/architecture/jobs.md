---
title: Jobs
type: architecture
status: active
owner: R1
updated: 2026-11-22
covers:
  - core/jobs/
  - apps/server/src/fource/server/worker.py
  - apps/server/src/fource/server/scheduled.py
tags: [4ce, architecture, runtime, server]
---

# Jobs

How 4CE does work outside a request: a job queue in the database, and the worker process that runs it. The code is [`core/jobs`](../../core/jobs/README.md); the worker command is [`worker.py`](../../apps/server/src/fource/server/worker.py) and the scheduled checkpoint [`scheduled.py`](../../apps/server/src/fource/server/scheduled.py).

## Queuing a job

- `enqueue(session, kind, payload=, run_at=, key=, max_attempts=)` runs in the caller's organisation session, so the job commits with the state that needs it, or not at all (master plan §6.3).
- A `kind` is lower-case and dotted (`ledger.checkpoint`). A `payload` is a JSON object of at most 16 KiB holding ids and small parameters, never document content or secrets.
- A `key` keeps at most one unfinished job per organisation: queuing a key that is still queued or running returns that job.
- On PostgreSQL the commit wakes listening workers (`NOTIFY fource_jobs`). The payload is empty: NOTIFY is per database and row-level security does not apply to it, so nothing about organisations crosses the channel.

## The jobs table

`jobs` (migration `0005`) belongs to one organisation per row and is under row-level security like every table ([database](database.md#row-level-security)). A job is `queued`, `running`, `done` or `failed`, with `run_at` (not before), `attempts` and `max_attempts`, a lease (`locked_until`) and the `holder` token of the worker that holds it, `last_error` and `finished_at`.

## How a worker runs a job

1. **Take.** One statement takes the organisation's oldest due job and holds it for a lease under a fresh holder token, and commits. PostgreSQL skips rows other workers hold (`FOR UPDATE SKIP LOCKED`); SQLite has no row locks, but its write lock lets one worker take a job at a time.
2. **Run.** The handler runs in the job's organisation session, and the job is marked `done` in the same transaction, only if the holder token still matches. A worker whose lease ran out and whose job another worker took finds no match, and its attempt's writes roll back: a job runs at least once, and its database effects commit at most once.
3. **Fail.** A failed attempt is queued again after 30 seconds, doubling up to an hour, until `max_attempts` (5 unless the job says otherwise, as `storage.erase` does); then the job is `failed`. Only a `FourceError`'s message or the error's class name is kept in `last_error`, cut to 1000 characters.
4. **Lost workers.** A `running` job whose lease ran out can be taken again; if that would pass `max_attempts`, it fails with "The last attempt did not finish" instead.

A worker visits every organisation in turn. On PostgreSQL it LISTENs on a connection of its own and also polls every 2 seconds; SQLite only polls.

## Kinds

- **`storage.erase`** (always run): deletes the bytes of a deleted file and marks its record erased ([file storage](storage.md#writing-reading-deleting)). Payload `{"file": "<file id>"}`, key `storage.erase:<file id>`, queued by `Storage.delete` in the caller's transaction with 30 attempts (the back-off doubles to an hour, so it keeps trying for about a day), and a lease of 5 minutes, longer than one S3 call with its three attempts.
- **`knowledge.ingest`** (always run): [scans and reads](knowledge.md#ingest) an uploaded document. Payload `{"document": "<document id>", "actor": "<user id>"}`, key `knowledge.ingest:<document id>`, queued by the upload, or by a [retry](knowledge.md#retry-and-removal), with 5 attempts. Its lease is the scan's timeout, the read's and 2 minutes more: 14 minutes unless `FOURCE_CLAMAV_TIMEOUT_SECONDS` or `FOURCE_KNOWLEDGE_PARSE_SECONDS` say otherwise. A PDF is read by the [readers](knowledge.md#pdfs) the settings name.
- **`knowledge.ocr`** (always run): [reads up to 5 pages](knowledge.md#ocr) with no text through the model gateway. The same payload, key `knowledge.ocr:<document id>:<first pending page>`, queued by ingest or by the OCR job before with 5 attempts. Its lease is the read's time, five pages' and 2 minutes more: 22 minutes unless `FOURCE_KNOWLEDGE_PARSE_SECONDS` or `FOURCE_KNOWLEDGE_OCR_PAGE_SECONDS` say otherwise. With no `FOURCE_KNOWLEDGE_OCR_MODEL` it fails the document and calls nothing.
- **`ledger.checkpoint`** (recurring, only when `FOURCE_LEDGER_CHECKPOINT_MINUTES` is set): below.

## Recurring and scheduled jobs

A recurring job is an ordinary job with the key `recurring:<kind>`: at the start of each pass the worker keeps one queued in every organisation, due one interval after the last one finished.

**Scheduled checkpoints** are the first: when `FOURCE_LEDGER_CHECKPOINT_MINUTES` is set (1 to 525600; off by default), the worker signs each organisation's ledger head that often with the installation key ([ledger](ledger.md#checkpoints-and-the-key)). Setting it is the operator's decision to let the worker sign ([ADR-0014](../adr/0014-ledger-with-signed-checkpoints.md) point 8); unset, nothing is signed. Each one writes the same `checkpoint` entry and file as `just ledger checkpoint`, the file before its commit, so every file signs an entry that exists. An empty ledger is left alone, and so is an idle one: when the newest entry is already a checkpoint made with the installation key there is nothing new to vouch for, so the job completes without signing (a hand-run `just ledger checkpoint` always signs). The file is written atomically ([ledger](ledger.md#checkpoints-and-the-key)), so a failed write leaves none behind. A file already there for the same entry (an earlier attempt's) is kept; one that signs another hash for that entry fails the job with "the chain may have been cut"; one that exists but can't be read as a checkpoint fails it with "unreadable checkpoint file …". Either way, run `just ledger verify`.

## The worker command

`fource-server worker [--once]` (`just worker`) first loads the signing key if checkpoints are on (and refuses to start without a usable one), opens the file store (`FOURCE_STORAGE`) and always runs `storage.erase` jobs, which delete the bytes of deleted files (5 minutes of lease, 30 attempts; [ADR-0044](../adr/0044-file-storage-behind-one-interface.md)) and `knowledge.ingest` jobs with the scanner `FOURCE_KNOWLEDGE_SCANNER` names and `knowledge.ocr` jobs with the model `FOURCE_KNOWLEDGE_OCR_MODEL` names (it refuses to start with an id the gateway wouldn't take), then checks its database role as the server does and refuses a superuser, a `BYPASSRLS` role or a table owner ([database](database.md#row-level-security)), and runs until stopped. `--once` runs the jobs that are due and exits, printing how many attempts it made; it exits 1 when any attempt or any organisation's pass failed, so cron and scripts can tell. The first SIGINT or SIGTERM lets the running job finish; a second stops at once. On Windows, Ctrl+C stops at once. Stopping at once prints `Stopped.` and exits 130. A database that isn't migrated says to run `just migrate`.

## Known limits

- **No heartbeats:** a handler must finish within its lease. The worker holds every job for the longest lease among its handlers, OCR's 22 minutes by default (`storage.erase` asks for 5 and the checkpoint for 2), so after a worker is lost, any job it held may wait that long before another takes it. One that doesn't may run twice; only one run commits, and effects outside the database (files) must be safe to repeat.
- **Finished jobs are kept;** there is no pruning and no priority yet.
- **SQLite:** one worker takes a job at a time, and nothing wakes a worker but its poll.
- **One query per organisation per pass,** to look for work.
- **PostgreSQL from a Windows host is untested** ([database](database.md#known-limits)).

## Decisions

[ADR-0040](../adr/0040-job-queue-on-postgresql.md) (the queue), [ADR-0014](../adr/0014-ledger-with-signed-checkpoints.md) (who signs checkpoints), [ADR-0010](../adr/0010-modular-monolith-on-one-database.md) point 5 (what needs PostgreSQL).

## Acceptance

On SQLite: `core/jobs/tests/` (each job taken once by five takers, a handler's writes commit with its job, a lost lease rolls back) and `apps/server/tests/test_scheduled.py`. On PostgreSQL, in CI's PostgreSQL job: `apps/server/tests/test_postgres.py` (jobs per organisation under row-level security, `SKIP LOCKED` with five takers and past a row another transaction holds, two staggered workers run a recurring interval once, a NOTIFY wakes a listener).
