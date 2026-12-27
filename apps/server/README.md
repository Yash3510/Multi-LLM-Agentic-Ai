# fource-server

The 4CE server: the API routes, the `fource-server` command and the one Alembic history for every package's tables ([ADR-0010](../../docs/adr/0010-modular-monolith-on-one-database.md)).

**Owner:** R1

## Migrations

- They live in `src/fource/server/migrations/versions/`, named `NNNN_what_it_does.py`, revision ids `"NNNN"`.
- They run on SQLite and PostgreSQL (batch mode). On PostgreSQL every organisation's table gets `fource.db.org_isolation_sql(table)`.
- Each one has a downgrade, and `tests/test_migrate.py` runs up, down and up again.
- The ledger (`0004`) grants the app role less: `org_isolation_sql(table, privileges=…)`, and adds insert-only triggers on both engines. A migration that rebuilds `ledger_entries` on SQLite (batch mode) must recreate its triggers.

## Running it

```
just dev                                    # migrate, then run on http://127.0.0.1:8000 with live reload
just worker              # run queued jobs; with FOURCE_LEDGER_CHECKPOINT_MINUTES it signs checkpoints
just worker --once       # run the jobs that are due now, then exit (1 if an attempt or an organisation's pass failed)
just migrate                                # bring the database schema up to date
just models              # the model server's kind and its models, with their contexts and capabilities
just setup-code          # while the server has no account: the code its setup form asks for
just create-user you@example.com --role Admin   # asks for the password twice
just approve-user them@example.com --role Author  # set an account's roles: approve a sign-up
just create-user them@example.com --role Author --replace-waiting  # give a sign-up to its email's owner
just ledger keygen       # once: the installation's signing key, in data/ledger/ (never committed)
just ledger checkpoint   # sign the chain head; keep the file it writes somewhere off this machine
just ledger verify       # check the chain; exit 0 verified, 1 problems, 2 not everything checked
```

`/api/health` also reports `storage` (`ok` or `unavailable`) and answers 503 when the file store is unavailable. It reports `models` too (`ok`, `unavailable` or `off`), never with a 503: a stopped model server leaves the rest of 4CE working ([model gateway](../../docs/architecture/models.md)). The worker always runs `storage.erase`, which deletes the bytes of deleted files. `migrate` creates the S3 bucket when `FOURCE_STORAGE=s3` and it is missing.

The smoke test (`tests/test_smoke.py`) starts the real `fource-server` command on a throwaway SQLite database, so CI proves it runs on Linux, Windows and macOS.

On Windows the server and its commands use a selector event loop, because psycopg's async mode needs one.

## Database role

On PostgreSQL the server refuses to start if its role is a superuser, has `BYPASSRLS`, or owns a table under row-level security (or is a member of the role that does, even without inheriting its rights), because the first two switch off the isolation between organisations and an owner could turn a table's row-level security or the ledger's trigger off. It connects at start-up to check, so an unreachable database fails start-up too. Connect it as `fource_app` through `FOURCE_DATABASE_URL`; `FOURCE_DATABASE_ADMIN_URL` (the owner) is for `migrate` only.

## Tests

```
uv run pytest apps/server
```
