---
title: API
type: architecture
status: active
owner: R1
updated: 2026-12-22
covers:
  - apps/server/src/fource/server/
tags: [4ce, architecture, server, security]
---

# API

The canonical contract between the 4CE server and its clients, the web UI first. The machine-readable form is the OpenAPI document at `GET /api/openapi.json`; this page says what the document can't. If the two disagree with the code, the code is the truth. The server is [`apps/server`](../../apps/server/README.md).

**One origin.** The UI and the API are served from the same host, and every API path starts with `/api`. The Swagger and ReDoc pages are off (they load assets from a CDN, and 4CE runs offline), so `/api/docs` does not exist.

## Endpoints

| Method and path | Needs | Body or answer |
| --- | --- | --- |
| `GET /api/health` | nothing | `{"status": "ok", "database": "ok", "redis": "off", "storage": "ok"}`; 503 when the database is down, a configured Redis can't be reached or the file store is unavailable ([ADR-0044](../adr/0044-file-storage-behind-one-interface.md)) |
| `POST /api/auth/signin` | nothing | sends `{"email", "password"}`; answers `{"user", "token", "expires_at"}` and sets two cookies |
| `GET /api/auth/session` | signed in | `{"id", "email", "display_name", "roles", "org"}` |
| `POST /api/auth/signout` | signed in, plus the CSRF header | ends the sign-in and clears the cookies |
| `GET /api/admin/users` | signed in, with Admin | everyone in the organisation, the signed-in Admin first, then by email: `[{"id", "email", "display_name", "roles", "org", "is_active", "locked_until", "last_signin_at", "created_at"}]` |
| `GET /api/openapi.json` | nothing | the full contract |

Details the table leaves out:

- **Health** has `status`, `database`, `redis` and `storage`. `redis` is `ok`, `unavailable` or `off` (no `FOURCE_REDIS_URL`; [live state](live.md#backends)). `storage` is `ok` or `unavailable`: the local folder can't be used, or the S3 bucket doesn't answer a `HEAD` within seconds ([file storage](storage.md)). It answers `"status": "unavailable"` with 503 when the database can't be reached, when a configured Redis can't, or when the file store can't: `{"status": "unavailable", "database": "ok", "redis": "unavailable", "storage": "ok"}`.
- **Sign-in** takes `email` (3 to 320 characters) and `password` (1 to 1024). It answers 200 with `user` (`id`, `email`, `display_name`, `roles`, `org`), `token` (the same value as the cookie, for scripts) and `expires_at` (UTC). The `org` is the organisation's slug, `FOURCE_ORG`. Each attempt is counted per client address first, before any password is checked ([live state](live.md#the-sign-in-rate-limit)): over the limit it answers 429 `rate_limited` with a `Retry-After` header, and when the limit can't be checked, 503 `rate_limit_unavailable`.
- **Sign-out** answers `204` with no body. A second sign-out with the same token answers 401 `not_authenticated`, like any call with a revoked token (`test_signing_out_by_bearer_needs_no_csrf_and_revokes` pins this for the session call, `test_a_second_sign_out_with_the_same_credentials_is_not_authenticated` for sign-out).
- **The people list** is a JSON array with one object per person: the session's fields, plus `is_active` (false once an Admin has stopped the person signing in), `locked_until` (when the lockout after failed sign-ins ends; `null` when there is none, including one that has run out), `last_signin_at` (the last successful sign-in; `null` if there was none) and `created_at`. Times are UTC. `roles` holds the roles' names as the session gives them, such as `"Skill Approver"`. Without Admin it answers 403 `forbidden` ([Roles and the guard](#roles-and-the-guard)).

## Roles and the guard

- **A route only some roles may use** takes `requires(role)` (in `deps.py`) where other routes take `SignedIn`. It reads the signed-in person's roles from the database on that request ([identity](identity.md#users-and-roles)), so taking a role away applies to the next call, and without the role it answers 403 `forbidden` naming it, before the route reads any data. `SignedInAdmin` is `requires(Role.ADMIN)`.
- **Only `GET /api/admin/users` has a guard today.** Every other endpoint needs only a sign-in until it gets its own (WP-ID-02).
- **Two 403s:** a client tells them apart by `code`. `csrf_failed` means a stale page; `forbidden` means a missing role, named in `role`.

## Cookies and CSRF

- **`fource_token`** is HttpOnly and SameSite=Strict, path `/`. The browser sends it automatically; JavaScript never sees it. **Ignore the `token` in the sign-in answer in a browser;** it is for scripts.
- **`fource_csrf`** is readable by JavaScript and SameSite=Strict, path `/`. A new random value is set at each sign-in.
- Both last as long as the token (`FOURCE_TOKEN_TTL_MINUTES`, 480 minutes by default), and both get the `Secure` flag when the request arrived over HTTPS.
- **The CSRF header:** every POST, PUT, PATCH or DELETE authenticated by the cookie must send the `fource_csrf` cookie's value as `X-CSRF-Token`, or the server answers 403 `csrf_failed`. Read it with `document.cookie` for each request. GET, HEAD and OPTIONS need no header.
- **Scripts** can send `Authorization: Bearer <token>` instead of cookies; that needs no CSRF header, and when it is present the cookies are ignored.
- **Signing in again replaces both cookies.** Signing out revokes the token on the server and clears both cookies. After the lifetime ends, any call answers 401 `not_authenticated`: send the person to the sign-in screen. How tokens work: [identity](identity.md#tokens).
- **Behind a TLS proxy,** the server sees plain HTTP and would leave `Secure` off. Start `fource-server serve` with `--forwarded-allow-ips` set to the proxy's address, so it trusts `X-Forwarded-Proto` ([Running it](#running-it)). **After upgrading from a release before 2026-11-01:** `serve` used to trust these headers from 127.0.0.1 without being told; it no longer does, so a TLS proxy on the same host now needs `--forwarded-allow-ips 127.0.0.1`, or session cookies lose `Secure`.

## Errors

Every error the application raises has the same shape:

```json
{ "error": { "code": "invalid_credentials", "message": "The email or password is wrong." } }
```

A 403 `forbidden` also names the role the request needs, and no other code sends `role`:

```json
{ "error": { "code": "forbidden", "message": "This needs the Admin role.", "role": "Admin" } }
```

| Code | Status | Show the person |
| --- | --- | --- |
| `invalid_credentials` | 401 | the message; the email is kept, the password field cleared |
| `account_locked` | 423 | the message (locked for 15 minutes after 5 failed attempts) |
| `rate_limited` | 429 | "try again in a minute"; the `Retry-After` header (seconds) says when |
| `not_authenticated` | 401 | the sign-in screen |
| `csrf_failed` | 403 | a reload prompt; it means the cookie and header disagree |
| `forbidden` | 403 | the message; the person is signed in but lacks the role in `role` |
| `validation_failed` | 422 | the message next to the form |
| `weak_password` | 422 | the message (a password needs 12 to 1024 characters); raised when a password is set, not by the endpoints today |
| `invalid_email` | 422 | the message; raised when a user is created, not by the endpoints today |
| `email_taken` | 409 | the message; raised when a user is created, not by the endpoints today |
| `cross_org_write` | 403 | a generic failure; a bug or an attack, never a normal path |
| `rate_limit_unavailable` | 503 | "signing in is paused, try again shortly"; the server can't check its sign-in rate limit (Redis is down) |
| `setup_incomplete` | 503 | "the server isn't set up", for an administrator: the database has no migrations yet (`just migrate`) |
| `not_found` | 404 | the not-found screen; no such path |
| `method_not_allowed` | 405 | a generic failure; a bug in the client |
| `http_error` | other | a generic failure; any other status Starlette raises itself |
| `storage_unavailable` | 503 | "files can't be kept or read right now", for an administrator: the file store can't be reached, refused 4CE's credentials, has no bucket (`just migrate`), or is a local folder another account can change ([file storage](storage.md#errors)) |
| `file_not_found` | 404 | the message; no such file in this organisation, or it was deleted |
| `file_too_large` | 413 | the message, which names the limit (`FOURCE_STORAGE_MAX_FILE_MB`) |
| `file_damaged` | 500 | a generic failure; the stored bytes are missing or differ from what was written |
| `internal_error` | 500 | a generic failure; the message says nothing about the cause, and the server logs it |

The four file codes (`storage_unavailable`, `file_not_found`, `file_too_large`, `file_damaged`) are raised by `fource.storage`; no endpoint serves files yet, so none of them reaches a client today (`migrate` prints `storage_unavailable`'s message, and health reports the store as `unavailable`).

Use `code` for logic and `message` for display. A code is never renamed; a new one may be added.

Starlette's own answers use the same envelope: an unknown path (including `/api/docs`) is 404 `not_found`, a wrong method is 405 `method_not_allowed` (with its `Allow` header), and any other status Starlette raises itself gets the generic code `http_error`. A request body that isn't valid JSON is `validation_failed`, 422. The OpenAPI document declares this envelope (`ErrorOut`) for the error statuses of each auth and admin route, in place of FastAPI's default 422 `HTTPValidationError`; `role` appears there as an optional string, never null.

## Running it

```
just setup                                     # once: Python, packages, git hooks, a .env with fresh secrets
just dev                                       # migrate, then serve on http://127.0.0.1:8000 with reload; SQLite, no Docker
just create-user you@example.com --role Admin  # once: asks for a password twice
just ledger keygen                             # once: the installation's signing key
```

The `fource-server` command (`uv run fource-server …`):

| Command | What it does |
| --- | --- |
| `serve [--host 127.0.0.1] [--port 8000] [--reload] [--forwarded-allow-ips IPS]` | runs the API with Uvicorn. It trusts no `X-Forwarded-*` header unless `IPS` (the proxies' addresses, comma-separated; never `*`, `0.0.0.0/0` or `::/0`) names the proxies. A refused `FOURCE_REDIS_URL` prints one message (never the URL) and exits 1 |
| `migrate` | brings the database schema up to date (as the admin URL when set); with `FOURCE_STORAGE=s3` it then creates the bucket if it is missing and prints `Created the bucket <name>.` or `Found the bucket <name>.` (exit 1 with the store's message when it can't be reached or refuses the request) |
| `create-user EMAIL --role ROLE [--role …] [--name NAME]` | adds a user in `FOURCE_ORG`; `ROLE` is one of the eight [roles](identity.md#users-and-roles); asks for the password twice, with no echo (it reads stdin only when there is no terminal) |
| `worker [--once]` | runs queued jobs, always including `storage.erase` (it opens the file store), and the scheduled ledger checkpoint when `FOURCE_LEDGER_CHECKPOINT_MINUTES` is set; `--once` runs the due jobs and exits (1 if any attempt or organisation pass failed). See [jobs](jobs.md#the-worker-command) |
| `ledger keygen` | creates the installation's Ed25519 signing key and its public key; never overwrites either (exit 1 if one exists) |
| `ledger checkpoint [--org SLUG] [--out DIR]` | signs the head of the organisation's ledger chain (default `FOURCE_ORG`), records it as the next entry, prints it and saves it to `<FOURCE_DATA_DIR>/ledger/checkpoints/` (`FOURCE_DATA_DIR` defaults to `data`) or `DIR`; exit 1 if there is no key, no organisation, no entries, or the file already exists or can't be saved (the entry is then still recorded; keep the printed JSON) |
| `ledger verify [--org SLUG] [--public-key FILE] [--checkpoints DIR]` | checks the chain and the checkpoint files; exit 0 verified, 1 problems or an unusable path or file, 2 nothing wrong found but signatures unchecked (no public key). It prints the id of the public key it checked against. A zero exit may still say the chain's length is not proven. See [ledger](ledger.md#verifying) |

- **Settings** come from the environment and `.env`: `FOURCE_SECRET_KEY` (required, 32 characters or more), `FOURCE_DATABASE_URL`, `FOURCE_DATABASE_ADMIN_URL`, `FOURCE_TOKEN_TTL_MINUTES`, `FOURCE_ORG` and `FOURCE_LEDGER_KEY_FILE` (the ledger signing key, default `<FOURCE_DATA_DIR>/ledger/signing-key.pem`, `data/…` unless `FOURCE_DATA_DIR` is set), `FOURCE_REDIS_URL` (unset: live state stays in the process; [live state](live.md)), `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE` (30, above 0), `FOURCE_LEDGER_CHECKPOINT_MINUTES` (unset: no scheduled checkpoints; 1 to 525600) and `FOURCE_OFFLINE` (true; nothing reads it yet). For [file storage](storage.md): `FOURCE_STORAGE` (`local`, the default, or `s3`), `FOURCE_STORAGE_MAX_FILE_MB` (512, 1 to 65536), `FOURCE_S3_ENDPOINT`, `FOURCE_S3_ACCESS_KEY` and `FOURCE_S3_SECRET_KEY` (all three needed with `s3`), `FOURCE_S3_BUCKET` (`fource`) and `FOURCE_S3_REGION` (`us-east-1`); the local store is `<FOURCE_DATA_DIR>/files`. See [database](database.md) for the PostgreSQL form.
- **Migrate before the first sign-in.** Without it (no organisation row, or no tables at all), sign-in answers `setup_incomplete`. So does sign-in on a database migrated only to `0003` (an install from before the ledger), since sign-in writes the ledger, and on one migrated only to `0007`, whose users table lacks `last_signin_at`: run `just migrate` after pulling. The session and sign-out calls need a valid token, which only a sign-in on a set-up database issues, so they can't reach an unmigrated database.
- **Start-up on PostgreSQL.** `serve` connects to the database before it answers, to check its role, and refuses to start (`UnsafeDatabaseRole`) if the role is a superuser, has `BYPASSRLS`, or owns a table under row-level security (or is a member of the role that does); connect as `fource_app` through `FOURCE_DATABASE_URL` ([database](database.md#row-level-security)). An unreachable database therefore fails start-up, where it used to start and answer `/api/health` with 503. SQLite is not checked.
- **Event loop.** On Windows the server and its commands use a selector event loop, because psycopg's async mode can't use the default one. Linux and macOS use the default.
- **Behind a proxy,** run `fource-server serve --forwarded-allow-ips <proxy address>`. Without it the server ignores `X-Forwarded-For` and `X-Forwarded-Proto`, so every client shares one sign-in count ([live state](live.md#the-sign-in-rate-limit)) and `Secure` stays off. The proxy must set or overwrite `X-Forwarded-For` (not pass a client's own through), and the address list must never be `*` or a network of every address (`0.0.0.0/0`, `::/0`): the command refuses them, because Uvicorn would then take the left-most entry, which the client wrote.
- **Using the API as a script:** sign in, keep the cookies, send the CSRF header.

```
curl -c jar -X POST localhost:8000/api/auth/signin -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"…"}'
curl -b jar localhost:8000/api/auth/session
curl -b jar -X POST localhost:8000/api/auth/signout \
  -H "X-CSRF-Token: $(awk '$6=="fource_csrf"{print $7}' jar)"
```

## Decisions

[ADR-0038](../adr/0038-signed-tokens-for-sign-in.md) (tokens, cookies, CSRF, revocation), [ADR-0035](../adr/0035-frontend-foundations.md) (one origin, generated types), [ADR-0014](../adr/0014-ledger-with-signed-checkpoints.md) (the ledger commands), [ADR-0026](../adr/0026-redis-for-live-state.md) (the sign-in rate limit, Redis in health), [ADR-0040](../adr/0040-job-queue-on-postgresql.md) (the worker command), [ADR-0044](../adr/0044-file-storage-behind-one-interface.md) (the file store in health, `migrate` and the worker), [ADR-0048](../adr/0048-managing-accounts.md) (the role guard, `forbidden` and its `role` key, the people list). The frontend side of the agreement: [frontend](frontend.md).
