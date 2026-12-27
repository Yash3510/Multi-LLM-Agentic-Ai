---
title: Database
type: architecture
status: active
owner: R1
updated: 2026-12-25
covers:
  - core/db/
  - apps/server/src/fource/server/migrations/
tags: [4ce, architecture, security, deploy]
---

# Database

How 4CE stores its rows, keeps one organisation's rows away from another's, and changes the schema. The code is [`core/db`](../../core/db/README.md) and the migrations in `apps/server`.

## Engines

- **SQLite** is the default (`sqlite+aiosqlite:///data/fource.db`), so the server runs with no setup. It needs SQLite 3.35 or newer, because the lockout counter uses `UPDATE … RETURNING`.
- **PostgreSQL** (18, see [services](services.md)) is the production engine. Set `FOURCE_DATABASE_URL` to a `postgresql+psycopg://` URL; [`.env.example`](../../.env.example) shows the form.
- **Two URLs on PostgreSQL.** The server connects as `fource_app` (`FOURCE_DATABASE_URL`). Migrations run as the owner role (`FOURCE_DATABASE_ADMIN_URL`); without it, they use the one URL.
- `Database` (in `fource.db`) wraps one async engine. On SQLite it creates the folder, and turns foreign keys on for every connection.

## Organisation sessions

`Database.org_session(org_id)` gives a session confined to one organisation, and commits on success. `Database.session()` is unscoped and for the `orgs` table and set-up only. `org_of(session)` returns the organisation an organisation session is confined to (and raises for any other session); the [ledger](ledger.md) uses it to find whose chain to extend. Three rules apply in code to every table that inherits `OrgScoped`:

1. **Reads are filtered** to the organisation (ORM selects, updates and deletes get the criterion added).
2. **New rows are stamped** with the organisation.
3. **Cross-organisation writes are refused** with `CrossOrgWrite` (403, `cross_org_write`): inserting, changing or deleting a row of another organisation, including one whose `org_id` was changed before the flush.

**The organisation lock.** `lock_org(session)` waits for, then holds, the session's organisation lock until its transaction ends, so that a check and the write it allows are one step across processes, such as setup's "no user yet" and its first admin ([identity](identity.md#setting-up-a-fresh-server)). Take it first in the session. On PostgreSQL it is `pg_advisory_xact_lock`, keyed by a 64-bit hash of the organisation's id (the app role can only read `orgs`, so it can't lock the organisation's row). On SQLite it is `UPDATE orgs SET slug = slug WHERE 0`, a write that touches no row: SQLite starts a transaction lazily and takes its write lock at the first write, so a check made first could be stale by the insert. SQLite's write lock is the whole database's, so there one organisation's lock holds back every writer, and a call that waits gives up after the driver's busy timeout (5 seconds by default) with `OperationalError`, where PostgreSQL waits as long as it takes. An error or a commit releases it on both engines.

**What the code guard does not cover.** It works on ORM flushes and ORM statements. Bulk or Core statements (`update()` and `insert()` built on a `Table`) and selects on `Table` objects are not scoped by it. PostgreSQL's row-level security is the backstop there.

## Row-level security

On PostgreSQL the same organisation is also enforced by the database:

- Each organisation session sets `fource.org_id` for its transaction (`set_config(…, true)`).
- `org_isolation_sql(table)` returns the statements a migration runs: `ENABLE` and `FORCE ROW LEVEL SECURITY` (FORCE applies the policy to the table's owner too), a policy named `org_isolation` whose `USING` and `WITH CHECK` are `org_id = NULLIF(current_setting('fource.org_id', true), '')::uuid`, and a grant of `SELECT, INSERT, UPDATE, DELETE` to the app role. An unset setting matches no rows. `org_isolation_sql(table, privileges=…)` grants fewer privileges to a table the app role must not change: the ledger grants `SELECT, INSERT` on `ledger_entries` and `SELECT, INSERT, UPDATE` on `ledger_heads` ([ledger](ledger.md#insert-only)). The function refuses any name that is not a plain lower-case identifier, and any privilege outside those four.
- **`fource_app`** (`APP_ROLE`) is `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`. [`deploy/config/postgres/10-app-role.sh`](../../deploy/config/postgres/10-app-role.sh) creates it, with `FOURCE_POSTGRES_APP_PASSWORD`, when PostgreSQL first creates its data volume. On an existing volume it does not run: create the role by hand.
- **The owner role** (`fource`, `FOURCE_POSTGRES_PASSWORD`) owns the tables and runs migrations. The server must not connect as it, as any superuser or `BYPASSRLS` role, or as any role that owns a table under row-level security or is a member of the role that does (even a NOINHERIT member, which can `SET ROLE` to it; on managed PostgreSQL the owner is often not a superuser, yet as owner it could turn off a table's forced row-level security or disable the ledger's trigger): on PostgreSQL it checks its own role at start-up and refuses to start (`UnsafeDatabaseRole`, a message naming the role and saying to connect as `fource_app` through `FOURCE_DATABASE_URL`). A database with no table under row-level security yet (not migrated) is not refused for ownership. The check connects, so an unreachable database fails start-up too; SQLite has no roles and is not checked.
- `orgs` has no policy: the app role may only read it.

## Migrations

- **Where:** `apps/server/src/fource/server/migrations/versions/`, one Alembic history for every package's tables, named `NNNN_what_it_does.py` (`0001` to `0012` today: organisations, users, revoked tokens, the [ledger](ledger.md) with its insert-only triggers, the [job queue](jobs.md), the file records and their delete guard, each user's last sign-in time, each organisation's settings, each user's token version, the knowledge tables and the [pack](packs.md) tables).
- **`0006`** adds `stored_files`, the record of each [stored file](storage.md), under forced row-level security with `SELECT`, `INSERT` and `UPDATE` granted to the app role and no `DELETE`: a record outlives its bytes. **`0007`** makes SQLite refuse what PostgreSQL's grants refuse: the trigger `stored_files_no_delete` aborts any `DELETE` on `stored_files` ("stored_files rows are never deleted"). The worker refuses a database from before `0006` (it reads `stored_files` at start-up and says to run `just migrate`).
- **`0008`** adds `users.last_signin_at`, a nullable UTC time that every successful sign-in sets ([identity](identity.md#users-and-roles)); no table, grant or policy changes. Nothing is backfilled: on a database upgraded from `0007` every user starts at null, and their earlier sign-ins stay in the [ledger](ledger.md) as `identity.signin.success`. A database not migrated that far fails with a missing column, which `column_missing` tells from other errors, so sign-in and the signed-in calls answer `setup_incomplete` until `just migrate`.
- **`0009`** adds `org_settings`, each organisation's settings, today only `signup` (`approval` or `off`, which a `CHECK` enforces), the [sign-up switch](identity.md#the-sign-up-switch). It holds one row per organisation (`org_id` is unique), made the first time an Admin changes a setting; until then each setting has its default. It is under forced row-level security with `SELECT`, `INSERT` and `UPDATE` granted to the app role and no `DELETE`: a setting changes, and its row stays. Until it has run, every call that reads the switch answers `setup_incomplete`.
- **`0010`** adds `users.token_version`, a non-null integer with a server default of 0, which fills the users already there; no table, grant or policy changes. Every token carries it, and raising it ends the account's sessions ([identity](identity.md#tokens)). A database not migrated that far fails with a missing column, so sign-in, sign-up and the signed-in calls answer `setup_incomplete` until `just migrate`.
- **`0011`** adds `collections`, `documents` and `document_pages`, the [knowledge](knowledge.md) tables, each under forced row-level security. The app role is granted `SELECT`, `INSERT` and `UPDATE` on `collections` and `documents` and no `DELETE`, because ledger entries name them; on `document_pages` it may delete too. On SQLite the triggers `collections_no_delete` and `documents_no_delete` abort a `DELETE` ("collections rows are never deleted", and the same for documents). One partial unique index, `documents_live_content`, lets a collection hold each content once among documents neither removed nor failed.
- **`0012`** adds `pack_versions` and `pack_files`, the [installed packs](packs.md#the-tables), each under forced row-level security. The app role is granted `SELECT`, `INSERT` and `UPDATE` on `pack_versions` and only `SELECT` and `INSERT` on `pack_files`, so it can delete from neither and can't change a file. On SQLite the triggers `pack_versions_no_delete`, `pack_files_no_delete` and `pack_files_no_update` abort the same ("pack_versions rows are never deleted", the same for `pack_files`, and "pack_files rows are never changed"). One partial unique index, `pack_versions_one_active`, allows one active version of a pack in an organisation. Nothing reads or writes the tables yet.
- **Batch mode** is on (`render_as_batch`), so SQLite can alter tables.
- **Dialect branches:** a migration runs the row-level security and grant statements only when the connection is PostgreSQL.
- **Downgrades** exist for every revision (`fource.server.migrate.downgrade`), used by tests; production upgrades are forward-only.
- **Running them:** `just migrate` (`fource-server migrate`) upgrades to the head. `just dev` migrates first. The migration environment uses the same event loop rules as the server ([API](api.md#running-it)).
- A new model must be imported in `migrations/env.py` so its table reaches the metadata.

## What needs PostgreSQL

The SQLite suite (`just test`) cannot show row-level security, so the tests marked `postgres` run only against PostgreSQL: the app role cannot read or write another organisation's rows, or turn row-level security off, and the paths that differ by engine (NUL and over-long values, `UPDATE … RETURNING`). On PostgreSQL they also cover the ledger (the app role can only add and read entries; the insert-only trigger refuses the owner too, though the owner can still disable it, which only checkpoints kept outside the database detect; concurrent writers keep the chain whole, including the very first entries of an empty ledger) and the start-up refusal of a role that bypasses row-level security, owns a table under it, or is a member of such an owner. They also cover the organisation lock: under the app role it holds one organisation at a time and not another, two setups at once make one admin, two Admins taking each other's Admin role take turns and leave one, and a change to the sign-up switch waits for one made meanwhile, which an Admin who has lost the role by then can't make. `create-user` waits for the lock too, and a takeover that waited leaves alone an account approved meanwhile. They also cover two transactions of one account at once: a sign-in that re-hashes the old password while a takeover is uncommitted neither restores it nor keeps its session. They also cover the organisation's settings: `org_settings` under forced row-level security with no `DELETE` for the app role, and out of another organisation's reach. They also cover [file storage](storage.md): `stored_files` under forced row-level security with no `DELETE` for the app role, and the app role unable to reach or delete another organisation's files. They also cover the [knowledge](knowledge.md) tables: forced row-level security, no `DELETE` on collections or documents for the app role, another organisation's rows out of reach, and the index that lets a collection hold each content once. They also cover the [pack](packs.md#the-tables) tables: forced row-level security, no `DELETE` on either for the app role and no `UPDATE` on `pack_files`, another organisation's rows out of reach, and one active version of a pack. They also cover the [jobs](jobs.md): row-level security per organisation, `SKIP LOCKED` with five takers and past a held row, two staggered workers running a recurring interval once, and a NOTIFY waking a listening worker. Run them with `just services`, `just test-postgres`, `just down`. CI runs them against a PostgreSQL 18 service in its own job.

To run them against a throwaway PostgreSQL on another port (when `localhost:5432` is a shared server you must not touch), start the same image on that port and set `FOURCE_TEST_POSTGRES_PORT` along with `FOURCE_POSTGRES_PASSWORD` and `FOURCE_POSTGRES_APP_PASSWORD`. The default stays 5432, which is what CI uses.

## Known limits

- **Windows and PostgreSQL.** psycopg's async mode doesn't run on Windows' default event loop. The server and its commands use a selector event loop so it can work, but PostgreSQL from a Windows host is not exercised in CI (unverified). Production runs on Linux.
- Bulk and Core statements are not scoped in code (above): a Core column select must filter by organisation explicitly, as `read_entries` does, because ScopedSession's confinement does not reach it (on SQLite that filter is the only guard).
- **The start-up role check looks at `current_user` only.** It does not catch a connection whose `session_user` is a more privileged role that has `SET ROLE`d down (`RESET ROLE` would undo it), nor, before PostgreSQL 16, a role with `CREATEROLE` (it can grant itself the owner's membership). Either needs a deliberately misconfigured role, so the check does not guard against them.
- **A SQLite batch rebuild of `ledger_entries` must recreate its insert-only triggers** (`ledger_entries_no_update`, `ledger_entries_no_delete`), **one of `stored_files` its trigger `stored_files_no_delete`, one of `collections` or `documents` its `_no_delete` trigger, and one of `pack_versions` or `pack_files` its `_no_delete` trigger and, for `pack_files`, `pack_files_no_update`**; a migration that rebuilds the table otherwise drops them silently.

## Decisions

[ADR-0010](../adr/0010-modular-monolith-on-one-database.md) (one database, isolation in both layers), [ADR-0014](../adr/0014-ledger-with-signed-checkpoints.md) (the ledger's insert-only tables). [ADR-0044](../adr/0044-file-storage-behind-one-interface.md) (the file records). [ADR-0048](../adr/0048-managing-accounts.md) (proposed; the organisation lock). Licences of the drivers: [ADR-0037](../adr/0037-licence-approvals-for-the-backend-stack.md). The services themselves: [services](services.md).
