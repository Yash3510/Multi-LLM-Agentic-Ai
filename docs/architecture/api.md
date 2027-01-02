---
title: API
type: architecture
status: active
owner: R1
updated: 2026-12-25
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
| `GET /api/health` | nothing | `{"status": "ok", "database": "ok", "redis": "off", "storage": "ok", "models": "off", "scanner": "ok"}`; 503 when the database is down, a configured Redis can't be reached or the file store is unavailable ([ADR-0044](../adr/0044-file-storage-behind-one-interface.md)), never for the model server or the malware scanner |
| `POST /api/auth/signin` | nothing | sends `{"email", "password"}`; answers `{"user", "token", "expires_at"}` and sets two cookies |
| `POST /api/auth/signup` | nothing | sends `{"email", "password", "name"}`; makes an account with no role and answers as sign-in does |
| `GET /api/setup` | nothing | `{"first_account": bool, "sign_up": bool}` |
| `POST /api/setup` | nothing | sends `{"code", "email", "password", "name"}`; makes the first account, an Admin, and answers as sign-in does |
| `GET /api/auth/session` | signed in | `{"id", "email", "display_name", "roles", "org"}` |
| `POST /api/auth/signout` | signed in, plus the CSRF header | ends the sign-in and clears the cookies |
| `GET /api/admin/users` | Admin | everyone in the organisation, the signed-in Admin first, then by email |
| `PATCH /api/admin/users/{id}` | Admin, plus the CSRF header | sends `{"roles"}`; sets that person's roles and answers with the person, as the list shows them, and `ledger`, the number of the entry that recorded it |
| `GET /api/admin/settings` | Admin | `{"signup", "server_signup"}`: the organisation's sign-up switch and the server's `FOURCE_SIGNUP` |
| `PATCH /api/admin/settings` | Admin, plus the CSRF header | sends `{"signup"}`; turns the organisation's sign-up on or off and answers as `GET` does |
| `GET /api/models` | signed in to an approved account | `{"reachable", "kind", "models": [{"id", "context_length"}]}`: the model server's chat models ([below](#the-model-list)) |
| `GET /api/collections` | signed in to an approved account | `{"collections", "may_create"}`: the organisation's [collections](#collections) |
| `POST /api/collections` | signed in to an approved account, plus the CSRF header | sends `{"name", "description", "classification"}`; answers 201 with the new collection, owned by the caller |
| `GET /api/collections/{id}` | signed in to an approved account | `{"collection", "documents", "limits", "may_upload"}` |
| `POST /api/collections/{id}/documents?name=` | the collection's owner or an Admin, plus the CSRF header | sends the file as the raw body; answers 201 `{"document", "duplicate"}`, or 200 when the collection already holds it ([below](#collections)) |
| `POST /api/collections/{id}/documents/{document_id}/retry` | the collection's owner or an Admin, plus the CSRF header | tries a failed document again; answers 202 with no body ([below](#collections)) |
| `DELETE /api/collections/{id}/documents/{document_id}` | the collection's owner or an Admin, plus the CSRF header | removes the document; answers 204 ([below](#collections)) |
| `GET /api/packs` | signed in to an approved account | `{"packs", "may_activate"}`: the organisation's installed [packs](#packs) |
| `GET /api/packs/{id}` | signed in to an approved account | one installed pack, with its rule packs and versions ([below](#packs)) |
| `PATCH /api/packs/{id}` | Admin or Pack Approver, plus the CSRF header | sends `{"active", "version"}`; turns the pack on or off and answers `{"pack", "ledger"}` ([below](#turning-a-pack-on-or-off)) |
| `GET /api/openapi.json` | nothing | the full contract |

Details the table leaves out:

- **Health** has `status`, `database`, `redis`, `storage`, `models` and `scanner`. `redis` is `ok`, `unavailable` or `off` (no `FOURCE_REDIS_URL`; [live state](live.md#backends)). `storage` is `ok` or `unavailable`: the local folder can't be used, or the S3 bucket doesn't answer a `HEAD` within seconds ([file storage](storage.md)). It answers `"status": "unavailable"` with 503 when the database can't be reached, when a configured Redis can't, or when the file store can't: `{"status": "unavailable", "database": "ok", "redis": "unavailable", "storage": "ok", "models": "off", "scanner": "ok"}`. `models` is `ok`, `unavailable` or `off` (no `FOURCE_MODEL_SERVER_URL`), after one GET of the model server's list, within 3 s ([model gateway](models.md)). It never changes `status` or the status code: the model server is often stopped on purpose, and calls then fail on their own ([ADR-0045](../adr/0045-model-gateway.md)). `scanner` is `ok`, `unavailable` or `off` (`FOURCE_KNOWLEDGE_SCANNER=none`), after one ping of clamd within 2 s ([knowledge](knowledge.md#malware-scanning)). It too changes neither: uploads still queue while clamd is down ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)).
- **Sign-in** takes `email` (3 to 320 characters) and `password` (1 to 1024). It answers 200 with `user` (`id`, `email`, `display_name`, `roles`, `org`), `token` (the same value as the cookie, for scripts) and `expires_at` (UTC). The `org` is the organisation's slug, `FOURCE_ORG`. Each attempt is counted per client address first, before any password is checked ([live state](live.md#the-sign-in-rate-limit)): over the limit it answers 429 `rate_limited` with a `Retry-After` header, and when the limit can't be checked, 503 `rate_limit_unavailable`.
- **Sign-up** takes `email` (3 to 320 characters), `password` (1 to 1024; a new password needs 12, or 422 `weak_password`) and `name` (optional, up to 200). It makes an account with no role, waiting for an admin to approve it, signs the person in and answers exactly as sign-in does: the same body and the same two cookies. Refusals: 403 `signup_closed` (`FOURCE_SIGNUP=off`, or an Admin has turned the organisation's sign-up off), 409 `setup_needed` (the server has no account yet), 409 `email_taken` (also when two sign-ups with one email race), 422 `weak_password`, `invalid_email` or `validation_failed`, 429 and 503 as sign-in. The first three are recorded in the ledger ([identity](identity.md#signing-up)).
- **Setup state** (`GET /api/setup`): `first_account` is true while the server has no account at all, so a client can show the setup form (the web app doesn't call this yet); `sign_up` is true when the sign-up link should show (`FOURCE_SIGNUP` and the organisation's [sign-up switch](identity.md#the-sign-up-switch) are both `approval`, and the first account exists). 503 `setup_incomplete` before `just migrate`.
- **Setup** (`POST /api/setup`) takes `code` (1 to 64 characters: the organisation's [setup code](identity.md#the-setup-code); case, spaces, hyphens (-) and the look-alikes O, I and L are forgiven), `email`, `password` and `name` as sign-up does. It makes the first account, with the role Admin, signs the person in and answers exactly as sign-in does. Refusals: 409 `setup_done` (an account exists, whatever the code), 403 `setup_code_wrong` (recorded in the ledger), 422 `weak_password`, `invalid_email` or `validation_failed` (setup stays open), 429 and 503 as sign-in, the 429 in sign-up's words and the 503 in setup's own. Of two setups sent at once, one makes the admin and the other gets `setup_done` ([identity](identity.md#setting-up-a-fresh-server)). `fource-server serve` prints the code on the console while setup is open and `fource-server setup-code` prints it alone ([Running it](#running-it)); `fource-server create-user` makes a first account without it.
- **One budget per client address.** Sign-in, setup and sign-up are counted together against `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`, so switching forms buys no more tries.
- **Sign-out** answers `204` with no body. A second sign-out with the same token answers 401 `not_authenticated`, like any call with a revoked token (`test_signing_out_by_bearer_needs_no_csrf_and_revokes` pins this for the session call, `test_a_second_sign_out_with_the_same_credentials_is_not_authenticated` for sign-out).
- **The people list** (`GET /api/admin/users`, [Admins only](#roles-and-the-guard)) gives everyone in the organisation, waiting and deactivated accounts too: each person's `id`, `email`, `display_name`, `roles` and `org`, as the session gives them, then `is_active`, `locked_until` (only while a lockout lasts: one that has run out stays stored until the next sign-in clears it, and shows as null), `last_signin_at` ([identity](identity.md#users-and-roles)) and `created_at`. The signed-in Admin comes first, then everyone else by email, sorted in Python so SQLite and PostgreSQL give the same order. Reading it writes no ledger entry ([ADR-0048](../adr/0048-managing-accounts.md), point 8).
- **Role changes** (`PATCH /api/admin/users/{id}`, Admins only) take `roles`: any of the eight ([identity](identity.md#users-and-roles)), or none. Each is kept once, in the eight's order, and the answer is the person as the people list shows them, plus `ledger` ([below](#the-role-changes-answer)). The change applies from that person's next request; with no role left, the account waits for approval again, as a new sign-up does. It is recorded as `config.change` unless the person already holds exactly those roles ([identity](identity.md#changing-roles)). Refusals, each changing nothing: 403 `forbidden` (the caller isn't an Admin, checked again once the organisation lock is held, so an Admin whose role was taken a moment before is refused too), 404 `not_found` (no such person in this organisation), 409 `last_admin` (no active Admin would be left), 422 `validation_failed` (a role that isn't one of the eight, or an id that isn't a UUID). Two Admins taking each other's Admin role at once take turns, and the second gets `forbidden`, so an Admin is always left ([ADR-0048](../adr/0048-managing-accounts.md), point 9).
- **The sign-up switch** (`GET` and `PATCH /api/admin/settings`, Admins only): `signup` is the organisation's own switch, `approval` until an Admin turns it `off`, and `server_signup` is `FOURCE_SIGNUP`, which the app can't change. Sign-up is open only while both are `approval`, so the server's `off` always wins ([ADR-0048](../adr/0048-managing-accounts.md), point 5). `PATCH` takes `signup` and answers as `GET` does. A change is recorded as `config.change`; setting the value it already has records nothing, and reading it records nothing ([identity](identity.md#the-sign-up-switch)). Refusals, each changing nothing: 403 `forbidden` (the caller isn't an Admin, checked again once the organisation lock is held, so an Admin whose role was taken a moment before is refused too) and 422 `validation_failed` (any other value, or none). Of two changes at once, the second waits for the first.

### The role change's answer

`ledger` is the number of the `config.change` entry the change wrote, the `seq` the [ledger](ledger.md) shows for it, or `null` when the person already held exactly the roles sent, so nothing was written. The field is always there.

```json
{
  "id": "01a2ad78-3292-74ae-a677-7369c733eb0b",
  "email": "grace@example.com",
  "display_name": "Grace",
  "roles": ["Reviewer", "Viewer"],
  "org": "default",
  "is_active": true,
  "locked_until": null,
  "last_signin_at": null,
  "created_at": "2026-12-25T13:51:05.362516Z",
  "ledger": 5
}
```

### The model list

`GET /api/models` gives the chat models of the configured [model server](models.md), to anyone signed in to an approved account, whatever their role:

```json
{
  "reachable": true,
  "kind": "ollama",
  "models": [
    { "id": "chat-model:latest", "context_length": 4096 },
    { "id": "vision-model:latest", "context_length": null }
  ]
}
```

- **It always answers 200** to such an account. With no model server configured, or one that can't be reached or used (the key refused, an error, a list that can't be read or that names a model by its file path), the answer is `{"reachable": false, "kind": null, "models": []}`. It never says why, and never carries the server's address, its key or any text from it: `fource-server models` tells an operator ([running it](#running-it)).
- **`id`** is the server's own name for the model. **`context_length`** is the context a request gets, or `null` while the server doesn't say ([where each kind says it](models.md#what-differs-per-server)).
- **Embedding models are left out** where the server marks them: Ollama, LM Studio and Bionic do. llama.cpp's server, vLLM and a generic server don't say, so theirs are listed with the chat models. A model Ollama would run on another host is never listed.
- **`kind`** is `llamacpp`, `ollama`, `vllm`, `lmstudio` or `generic`; it is also `null` when an empty list leaves the [kind unknown](models.md#finding-the-servers-kind), with `reachable` still true.
- **The list may be up to a minute old:** the gateway holds the list it last read, and while that is under a minute old a request asks the model server nothing, so a server stopped within that minute still shows. Reading the list takes one or two requests to the model server, by kind. No model is called and no ledger entry is written.
- **Not every answer is held.** A read that fails holds nothing: once no list under a minute old is left, a server that is down or refuses the key is asked on every request. And with `FOURCE_MODEL_SERVER_KIND=auto`, a server whose [kind isn't kept](models.md#finding-the-servers-kind) (a generic one that lists no model) is searched and read again on every request.
- **It can take a while.** When no list that new is held, the answer waits for the model server within `FOURCE_MODEL_TIMEOUT_SECONDS`, and a llama.cpp server still loading its model is waited out. Show the rest of the screen without it.

### Collections

A collection is a named set of documents ([knowledge](knowledge.md)). Every approved account reads all of its organisation's collections and may create one, which it then owns, whatever its role ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)). A collection in a list, a view or the answer to creating one looks like this:

```json
{
  "id": "01a2ad78-3292-74ae-a677-7369c733eb0b",
  "name": "Handbooks",
  "description": "How the team works.",
  "classification": "INTERNAL",
  "owner": { "id": "01a2ad70-91c4-7d0e-9c02-4f1f0a0e6f11", "name": "Ada" },
  "documents": 0,
  "ingesting": 0,
  "last_parsed_at": null
}
```

- **Creating** sends `name` (1 to 100 printable characters once trimmed), `description` (optional, up to 1,000, line breaks allowed) and `classification` (optional: `PUBLIC`, `INTERNAL`, the default, `CONFIDENTIAL` or `RESTRICTED`; stored, not enforced). A name is taken once in an organisation, exactly as written: 409 `collection_name_taken`. Anything else unusable is 422 `validation_failed`. It writes `knowledge.collection.create` ([ledger](ledger.md)).
- **The list** (`collections`) is by name, whatever its case. `may_create` is true for every approved account.
- **The counts** leave removed documents out: `documents` are those read, `ingesting` those still being scanned or read (not one whose job failed for good), and `last_parsed_at` is when one last was. `owner.name` is the owner's display name, empty when the account has none.
- **The view** adds `documents` (each with `id`, `name`, `kind`, `size`, `sha256`, `state`, `reason_code`, `reason`, `scan`, `ocr_pages`, `added_at` and `added_by`), `limits` (`kinds`, the accepted extensions, and `max_bytes`) and `may_upload`, true for the owner and for an Admin. Documents are newest first, without removed ones. `state` is `scanning`, `parsing`, `parsed` or `failed`, as the [worker](knowledge.md#ingest) leaves it; with no worker running, an upload stays `scanning`. A scanned PDF stays `parsing` while [OCR](knowledge.md#ocr) reads it, and `ocr_pages` says afterwards how many pages a model read. A failed document has a `reason_code` and a `reason` in words; one whose job failed for good is shown as `failed` with `retries_exhausted`.
- **Uploading** sends the file itself as the body, not a form: a form would be read before the guard has run. The file's name goes in the query as `name` (1 to 255 printable characters, else 422 `invalid_file_name`; with no `name` at all, 422 `validation_failed`). Its extension, in any case, must be `.txt`, `.md`, `.csv`, `.pdf`, `.docx`, `.xlsx` or `.pptx`. A PDF must start with `%PDF-`, an Office file with a zip's header, and the first 64 KiB of the others must be UTF-8 with no NUL, else 415 `unsupported_file_type`. The `Content-Type` sent is ignored. A file over `FOURCE_KNOWLEDGE_MAX_FILE_MB` (50) is 413 `file_too_large`, from `Content-Length` before a byte is read, or as the bytes arrive.
- **The same content again** in a collection answers 200 with the document already there and `duplicate` true, whatever its name; the new copy is deleted. A removed or failed document doesn't count, nor does one whose job failed for good, which is then marked `failed`.
- **Retrying** a failed document sends it back to `scanning`; read the collection to follow it. 409 `document_not_failed` when it didn't fail, `document_refused` when the malware scan refused it and its file is deleted, and `duplicate_document` when the collection now holds the same content in another document ([knowledge](knowledge.md#retry-and-removal)).
- **Removing** a document, in any state, takes it out of the list and the counts and deletes its pages and file. The same content can then be uploaded again.
- **A document id** is looked up in the collection in the path: one that is removed, unknown or another collection's is 404 `document_not_found`.
- **An id** of another organisation's collection, or of none, is 404 `collection_not_found`; one that isn't a UUID is 422 `validation_failed`.

### Packs

The installed [packs](packs.md) of the organisation, which every approved account reads, whatever its role. There is no install route: the server's operator installs a pack [from the command line](#running-it). Reading writes no ledger entry.

`GET /api/packs` answers `{"packs", "may_activate"}`, the packs by id. `may_activate` is true for an Admin and a Pack Approver, who may [turn a pack on or off](#turning-a-pack-on-or-off). A pack is described as its active version says it, or its newest installed version when none is active:

```json
{
  "id": "example-sector",
  "title": "Example Sector",
  "summary": "Decisions about example records against an example rulebook.",
  "kind": "sector",
  "risk_tier": 2,
  "version": "0.3.0",
  "active": false,
  "versions_installed": 1,
  "depends": [{ "id": "example-department", "version": ">=0.2 <1.0" }],
  "locale": "en-IN",
  "subjects": [{ "id": "example-sector/record", "label": "Record" }],
  "roles": [{ "id": "example-sector/preparer", "label": "Preparer", "core_role": "Author" }],
  "signatures": {
    "author": { "key": "ed25519:example-author", "signed_at": "2026-10-12T10:00:00Z" },
    "approver": null
  },
  "verified": false,
  "tests": { "total": 2, "state": "not_run" }
}
```

[The registry](packs.md#the-registry) says what each field holds. `signed_at` is the text the pack gave, so it may have no seconds or offset. `verified` is false: no signature is checked yet, so show none as checked.

`GET /api/packs/{id}` answers those fields, then:

- `locales`, `min_profile` (`null` when the pack names none) and `sha256`, the [pack hash](packs.md#the-pack-hash).
- `rule_packs`, each with `id`, `title`, `effective_from`, `approved`, `missing_reading`, `tests` (how many) and `rules`, each rule with `id`, `type`, `parameter` and `clauses`.
- `versions`, newest first, each with `version`, `sha256`, `installed_at`, `ledger` (the number of the entry that installed it) and `active`.

An id that is not installed in the organisation is 404 `pack_not_found`. Before the database has the [pack tables](#running-it), the three pack routes answer 503 `setup_incomplete`.

#### Turning a pack on or off

`PATCH /api/packs/{id}` is for an Admin or a Pack Approver. It sends `{"active": true}` to [activate](packs.md#activating) a version or `{"active": false}` to [retire](packs.md#retiring) the active one. `version` (`x.y.z`) picks which installed version to activate, the newest when it is absent or `null`; turning a pack off reads no `version`.

It answers `{"pack", "ledger"}`: the pack as `GET /api/packs` now lists it, and the number of the [`pack.activate` or `pack.retire` entry](ledger.md) the change wrote, or `null` when the pack already was as asked, so nothing was written. The pack is read after the change has committed.

Each refusal writes nothing, and its `message` is a whole sentence to show as it is:

- 403 `forbidden` for anyone else, before the body's fields are checked. A body sent as JSON that doesn't parse is decoded before the guard runs, so it is 422 `validation_failed` for any caller, signed in or not.
- 404 `pack_not_found`, or `pack_version_not_found` for a version that isn't installed.
- 409 from activating: `pack_version_active`, `pack_altered`, `pack_rules_not_approved`, `pack_not_signed`, `pack_tests_cannot_run`, `pack_tests_failed` and `pack_needs` ([what each checks](packs.md#activating)).
- 409 from retiring: `pack_needed_by`.
- 422 `validation_failed` for a body with no `active`, or a `version` that isn't `x.y.z`.

**The server as shipped activates no pack:** nothing can check a signature before WP-PK-03, so a version that passes the earlier checks is 409 `pack_not_signed`. Retiring works.

## Roles and the guard

- **Every signed-in endpoint but the session and sign-out needs an approved account,** one with at least one role ([ADR-0048](../adr/0048-managing-accounts.md), point 6). Such a route takes `Approved` (in `deps.py`) where those two take `SignedIn`, `requires(role)` when only one role may use it, or `requires_any(*roles)` when any one of several may. An account waiting for an Admin's approval (a sign-up, which has no role yet) gets 403 `approval_pending` from every other endpoint, and can still read its own session and sign out.
- **`requires(role)`** builds on `Approved`: an approved account without the role gets 403 `forbidden`, which names the role in `role`. Both read the person's roles from the database on that request ([identity](identity.md#users-and-roles)), so a role taken away applies to the next call, and both refuse before the route reads any data, writing no ledger entry.
- **`requires_any(*roles)`** is the same guard for several roles: holding any one of them is enough, and the 403 `forbidden` names them all, as in `"This needs the Admin or Pack Approver role."` with `"role": "Admin, Pack Approver"`. [Turning a pack on or off](#turning-a-pack-on-or-off) takes it.
- **The people list is the first route that needs a role:** `GET /api/admin/users` takes `requires(Role.ADMIN)`, so anyone else approved gets 403 `forbidden` with `"role": "Admin"`.
- **A test walks the app's routes** (`apps/server/tests/test_guard.py`): only health, sign-in, sign-up and both setup calls may skip signing in, and only the session and sign-out may skip approval, so a new endpoint that forgets the guard fails it. It reads each route as FastAPI serves it, those of included routers too, and lists a WebSocket or a mounted app by its kind, to be checked by hand.
- **Three 403s,** told apart by `code`: `csrf_failed` means a stale page, `approval_pending` an account still waiting for an Admin, and `forbidden` a missing role, named in `role` (every role that would do, when more than one would).

## Cookies and CSRF

- **`fource_token`** is HttpOnly and SameSite=Strict, path `/`. The browser sends it automatically; JavaScript never sees it. **Ignore the `token` in the sign-in answer in a browser;** it is for scripts.
- **`fource_csrf`** is readable by JavaScript and SameSite=Strict, path `/`. A new random value is set at each sign-in.
- Both last as long as the token (`FOURCE_TOKEN_TTL_MINUTES`, 480 minutes by default), and both get the `Secure` flag when the request arrived over HTTPS.
- **The CSRF header:** every POST, PUT, PATCH or DELETE authenticated by the cookie must send the `fource_csrf` cookie's value as `X-CSRF-Token`, or the server answers 403 `csrf_failed`. Read it with `document.cookie` for each request. GET, HEAD and OPTIONS need no header.
- **Scripts** can send `Authorization: Bearer <token>` instead of cookies; that needs no CSRF header, and when it is present the cookies are ignored.
- **Signing in again replaces both cookies.** Signing out revokes the token on the server and clears both cookies. After the lifetime ends, any call answers 401 `not_authenticated`: send the person to the sign-in screen. So does a token whose account has since been [taken over](identity.md#taking-over-a-waiting-account), and one issued before migration `0010`, which carries no token version. How tokens work: [identity](identity.md#tokens).
- **Behind a TLS proxy,** the server sees plain HTTP and would leave `Secure` off. Start `fource-server serve` with `--forwarded-allow-ips` set to the proxy's address, so it trusts `X-Forwarded-Proto` ([Running it](#running-it)). **After upgrading from a release before 2026-11-01:** `serve` used to trust these headers from 127.0.0.1 without being told; it no longer does, so a TLS proxy on the same host now needs `--forwarded-allow-ips 127.0.0.1`, or session cookies lose `Secure`.

## Errors

Every error the application raises has the same shape:

```json
{ "error": { "code": "invalid_credentials", "message": "The email or password is wrong." } }
```

A 403 `forbidden` also names the role the request needs, or every role that may make it, separated by commas ([the guard](#roles-and-the-guard)), and no other code sends `role`:

```json
{ "error": { "code": "forbidden", "message": "This needs the Admin role.", "role": "Admin" } }
```

| Code | Status | Show the person |
| --- | --- | --- |
| `invalid_credentials` | 401 | the message; the email is kept, the password field cleared |
| `account_locked` | 423 | the message (locked for 15 minutes after 5 failed attempts) |
| `rate_limited` | 429 | "try again in a minute"; the `Retry-After` header (seconds) says when. Sign-in, setup and sign-up share the count |
| `not_authenticated` | 401 | the sign-in screen |
| `csrf_failed` | 403 | a reload prompt; it means the cookie and header disagree |
| `approval_pending` | 403 | the waiting page: the account has no role until an Admin approves it; its session and sign-out still work |
| `forbidden` | 403 | the message; the person is signed in but lacks the role in `role` |
| `validation_failed` | 422 | the message next to the form |
| `weak_password` | 422 | the message (a password needs 12 to 1024 characters), next to the password field; setup and sign-up |
| `invalid_email` | 422 | the message, next to the email field; setup and sign-up |
| `email_taken` | 409 | the message; sign-up: the email already has an account (sign in instead) |
| `setup_done` | 409 | the sign-in screen: the server already has an account |
| `setup_code_wrong` | 403 | the message, next to the code field |
| `signup_closed` | 403 | the message: this server takes no sign-ups (`FOURCE_SIGNUP=off`, or an Admin turned sign-up off) |
| `setup_needed` | 409 | the setup screen: the server has no account yet |
| `last_admin` | 409 | the message: make someone else an Admin first |
| `collection_not_found` | 404 | the not-found screen: no such collection in this organisation |
| `collection_name_taken` | 409 | the message, next to the name field |
| `not_collection_owner` | 403 | the message: only the collection's owner or an Admin may change it |
| `invalid_file_name` | 422 | the message: the upload's `name` can't be a file's |
| `unsupported_file_type` | 415 | the message: the extension isn't one a collection takes, or the content isn't what it says |
| `document_not_found` | 404 | the message: no such document in this collection, or it was removed; reload the collection |
| `document_not_failed` | 409 | the message: only a failed document can be tried again; reload the collection |
| `document_refused` | 409 | the message: the malware scan refused the file, so it can only be removed |
| `duplicate_document` | 409 | the message: the collection already holds this content |
| `pack_not_found` | 404 | the not-found screen: no such pack installed in this organisation |
| `pack_version_not_found` | 404 | the message: that version of the pack isn't installed; reload the pack |
| `pack_version_active` | 409 | the message: retire the active version first |
| `pack_altered` | 409 | the message, for an administrator: the stored pack changed after it was installed |
| `pack_rules_not_approved` | 409 | the message: a rule pack names no approver |
| `pack_not_signed` | 409 | the message: a signature is missing or can't be checked; on the server as shipped, every activation that gets this far |
| `pack_tests_cannot_run` | 409 | the message: nothing can run some of the pack's tests yet |
| `pack_tests_failed` | 409 | the message, which names the tests that failed |
| `pack_needs` | 409 | the message: activate the packs it depends on first |
| `pack_needed_by` | 409 | the message: retire the packs that need this one first |
| `cross_org_write` | 403 | a generic failure; a bug or an attack, never a normal path |
| `rate_limit_unavailable` | 503 | "paused, try again shortly"; the server can't check its rate limit (Redis is down), so it refuses sign-in, setup and sign-up |
| `setup_incomplete` | 503 | "the server isn't set up", for an administrator: the database isn't migrated, or not as far as this version needs (`just migrate`) |
| `not_found` | 404 | the not-found screen: no such path. From a role change, the message, then reload the people list: the person isn't in this organisation |
| `method_not_allowed` | 405 | a generic failure; a bug in the client |
| `http_error` | other | a generic failure; any other status Starlette raises itself |
| `storage_unavailable` | 503 | "files can't be kept or read right now", for an administrator: the file store can't be reached, refused 4CE's credentials, has no bucket (`just migrate`), or is a local folder another account can change ([file storage](storage.md#errors)) |
| `file_not_found` | 404 | the message; no such file in this organisation, or it was deleted |
| `file_too_large` | 413 | the message, which names the limit: `FOURCE_KNOWLEDGE_MAX_FILE_MB` for a document |
| `file_damaged` | 500 | a generic failure; the stored bytes are missing or differ from what was written |
| `model_unavailable` | 503 | "the model can't be reached right now": no model server is configured, or it can't be reached, refused the key, or is still loading or busy ([model gateway](models.md#errors)) |
| `model_timeout` | 504 | the message; the model server took too long |
| `model_failed` | 502 | a generic failure; the model server answered with an error or an answer that can't be used |
| `model_context_exceeded` | 413 | the message: the input doesn't fit the model; shorten it |
| `model_unsupported` | 503 | "for an administrator": the model isn't served, or can't do what was asked |
| `internal_error` | 500 | a generic failure; the message says nothing about the cause, and the server logs it |

The four file codes (`storage_unavailable`, `file_not_found`, `file_too_large`, `file_damaged`) are raised by `fource.storage`. An [upload](#collections) can answer `storage_unavailable` and `file_too_large`; no endpoint reads a file back yet (`migrate` prints `storage_unavailable`'s message, and health reports the store as `unavailable`). The five model codes (`model_unavailable`, `model_timeout`, `model_failed`, `model_context_exceeded`, `model_unsupported`) are raised by `fource.models`; no endpoint calls a model yet, so none of them reaches a client either (`fource-server models` prints the message, and [the model list](#the-model-list) answers `reachable: false`).

Use `code` for logic and `message` for display. A code is never renamed; a new one may be added.

Starlette's own answers use the same envelope: an unknown path (including `/api/docs`) is 404 `not_found`, a wrong method is 405 `method_not_allowed` (with its `Allow` header), and any other status Starlette raises itself gets the generic code `http_error`. A request body that isn't valid JSON is `validation_failed`, 422. The OpenAPI document declares this envelope (`ErrorOut`) for the error statuses of each auth, setup and collection route, in place of FastAPI's default 422 `HTTPValidationError`; `role` appears there as an optional string, never null.

## Running it

```
just setup                                     # once: Python, packages, git hooks, a .env with fresh secrets
just dev                                       # migrate, then serve on http://127.0.0.1:8000 with reload; SQLite, no Docker
just create-user you@example.com --role Admin  # once: asks for a password twice
just setup-code                                # or, for the first account from a browser: the code its form asks for
just ledger keygen                             # once: the installation's signing key
```

The `fource-server` command (`uv run fource-server …`):

| Command | What it does |
| --- | --- |
| `serve [--host 127.0.0.1] [--port 8000] [--reload] [--forwarded-allow-ips IPS]` | runs the API with Uvicorn. It trusts no `X-Forwarded-*` header unless `IPS` (the proxies' addresses, comma-separated; never `*`, `0.0.0.0/0` or `::/0`) names the proxies. A refused `FOURCE_REDIS_URL` prints one message (never the URL) and exits 1. While setup is open it then prints, once (a `--reload` restart doesn't repeat it), `This server has no account yet. Open it in a browser and enter this setup code: <code>`, on stdout and never through logging. It prints no such line once an account exists, or when the database isn't migrated, can't be read or doesn't answer within 5 seconds, none of which by itself stops it |
| `migrate` | brings the database schema up to date (as the admin URL when set); with `FOURCE_STORAGE=s3` it then creates the bucket if it is missing and prints `Created the bucket <name>.` or `Found the bucket <name>.` (exit 1 with the store's message when it can't be reached or refuses the request) |
| `create-user EMAIL --role ROLE [--role …] [--name NAME] [--replace-waiting]` | adds a user in `FOURCE_ORG`; `ROLE` is one of the eight [roles](identity.md#users-and-roles); asks for the password twice, with no echo (it reads stdin only when there is no terminal), and prints `Created <email> (<roles>).` It holds the organisation lock, as setup does. With `--replace-waiting`, an email whose account is still waiting (no role) is [taken over](identity.md#taking-over-a-waiting-account) instead: the account gets this password, these roles and this name (or none), can sign in, and loses every session; it prints `Took over the waiting account <email> (<roles>).` An account with a role is refused, as a taken email is without the flag: one line and exit 1 |
| `approve-user EMAIL --role ROLE [--role …]` | sets the roles of the account with that email in `FOURCE_ORG`, matched as sign-in matches it: approves a sign-up, or changes anyone's. It is the people list's role change, with no Admin to check, recorded as the system's ([identity](identity.md#changing-roles)); an unknown email, or a change that would leave no active Admin, is one line and exit 1 |
| `packs install FOLDER` | [installs](packs.md#from-the-command-line) the pack in `FOLDER`, a folder on the server's machine, in `FOURCE_ORG`, recorded as the system's. It prints `Installed <id> <version> (sha256 <first 12>).`, `<id> <version> is already installed.` or `Added the approver's signature to <id> <version>.` (naming whose it added), exit 0. A folder that can't be read safely or breaks the specs prints one line for each problem without opening the database, and a version installed with other content or another signature prints one line; both exit 1 |
| `packs list` | prints one line for each installed version in `FOURCE_ORG`, by pack id and then version: `<id>  <version>  active` or `inactive`, then the first 12 characters of its [hash](packs.md#the-pack-hash); `No pack is installed.` when there is none |
| `setup-code` | while setup is open, prints the [setup code](identity.md#the-setup-code) of `FOURCE_ORG` alone on stdout (exit 0), so a script can capture it; it writes no row (on SQLite a missing database file is created, empty). Once any account exists (`Setup is closed: this server already has an account.`), before `just migrate`, or when the database can't be read (only the error's class is named), it prints one line on stderr and exits 1 |
| `models` (`just models`) | finds the model server's kind if it must and prints `Server kind: <kind>` (left out when an empty list leaves the [kind unknown](models.md#finding-the-servers-kind)), then one line for each model it serves: `<id>  context <tokens or unknown>`, then what the server says it can do (`vision`, `embeddings`, `thinking`) and `not loaded` where it says so. Exit 0, also with no models (`The model server serves no models yet.`). Exit 1 with one line when no server is configured, or when it can't be used (unreachable, the key refused, a model listed by its file path): never the URL or the key ([model gateway](models.md)) |
| `worker [--once]` | runs queued jobs, always including `storage.erase` (it opens the file store), `knowledge.ingest` and `knowledge.ocr`, and the scheduled ledger checkpoint when `FOURCE_LEDGER_CHECKPOINT_MINUTES` is set; `--once` runs the due jobs and exits (1 if any attempt or organisation pass failed). See [jobs](jobs.md#the-worker-command) |
| `ledger keygen` | creates the installation's Ed25519 signing key and its public key; never overwrites either (exit 1 if one exists) |
| `ledger checkpoint [--org SLUG] [--out DIR]` | signs the head of the organisation's ledger chain (default `FOURCE_ORG`), records it as the next entry, prints it and saves it to `<FOURCE_DATA_DIR>/ledger/checkpoints/` (`FOURCE_DATA_DIR` defaults to `data`) or `DIR`; exit 1 if there is no key, no organisation, no entries, or the file already exists or can't be saved (the entry is then still recorded; keep the printed JSON) |
| `ledger verify [--org SLUG] [--public-key FILE] [--checkpoints DIR]` | checks the chain and the checkpoint files; exit 0 verified, 1 problems or an unusable path or file, 2 nothing wrong found but signatures unchecked (no public key). It prints the id of the public key it checked against. A zero exit may still say the chain's length is not proven. See [ledger](ledger.md#verifying) |

- **Settings** come from the environment and `.env`: `FOURCE_SECRET_KEY` (required, 32 characters or more), `FOURCE_DATABASE_URL`, `FOURCE_DATABASE_ADMIN_URL`, `FOURCE_TOKEN_TTL_MINUTES`, `FOURCE_ORG` and `FOURCE_LEDGER_KEY_FILE` (the ledger signing key, default `<FOURCE_DATA_DIR>/ledger/signing-key.pem`, `data/…` unless `FOURCE_DATA_DIR` is set), `FOURCE_REDIS_URL` (unset: live state stays in the process; [live state](live.md)), `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE` (30, above 0; sign-in, setup and sign-up share it), `FOURCE_SIGNUP` (`approval`, the default: anyone may ask for an account and an admin approves it; or `off`, which no Admin can override from the app: their [switch](identity.md#the-sign-up-switch) can only close sign-up further), `FOURCE_LEDGER_CHECKPOINT_MINUTES` (unset: no scheduled checkpoints; 1 to 525600) and `FOURCE_OFFLINE` (true; nothing reads it yet). For [file storage](storage.md): `FOURCE_STORAGE` (`local`, the default, or `s3`), `FOURCE_STORAGE_MAX_FILE_MB` (512, 1 to 65536), `FOURCE_S3_ENDPOINT`, `FOURCE_S3_ACCESS_KEY` and `FOURCE_S3_SECRET_KEY` (all three needed with `s3`), `FOURCE_S3_BUCKET` (`fource`) and `FOURCE_S3_REGION` (`us-east-1`); the local store is `<FOURCE_DATA_DIR>/files`. For the [model server](models.md#configuration): `FOURCE_MODEL_SERVER_URL` (unset: off), `FOURCE_MODEL_SERVER_API_KEY`, `FOURCE_MODEL_SERVER_KIND` (`auto`), `FOURCE_MODEL_TIMEOUT_SECONDS` (300, 1 to 3600) and `FOURCE_MODEL_CONCURRENCY` (4 per process, 1 to 64). See [database](database.md) for the PostgreSQL form.
- **Migrate before the first sign-in.** Without it (no organisation row, or no tables at all), sign-in, sign-up and both setup calls answer `setup_incomplete`. So does sign-in on a database migrated only to `0003` (an install from before the ledger) or only to `0007`: neither has each user's last sign-in time (`users.last_signin_at`), which sign-in reads first. Run `just migrate` after pulling. On a database migrated only to `0008`, which has no settings table, so do the sign-up switch's two calls, setup's state and sign-up. On one migrated only to `0009`, which has no `users.token_version`, sign-in, sign-up, setting up the first account and every signed-in call answer `setup_incomplete`, and the account commands say the database isn't set up. A token from before `0010` carries no version, so it answers 401 `not_authenticated` instead. `0011` adds the [knowledge](knowledge.md) tables: on a database migrated only to `0010`, the collection routes, uploading included, answer `setup_incomplete`. `0012` adds the [pack](packs.md) tables: on a database migrated only to `0011`, the pack routes answer `setup_incomplete` and the `packs` commands say the database isn't set up.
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

## Known limits

What a client and an operator should know about accounts ([ADR-0048](../adr/0048-managing-accounts.md), consequences):

- **Sign-up reveals that an email has an account** (`email_taken`), as a lockout already does; the per-address limit bounds how fast each address can probe.
- **Whoever can read the server's console output** (the systemd journal, `docker logs`) can set up a fresh server, and the code works until setup is done.
- **Nothing checks a sign-up's email.** Confirm out of band who asked before approving; when someone took a colleague's email, the operator [takes the account over](identity.md#taking-over-a-waiting-account).
- **People are never deleted, and a waiting account can't be declined yet.** It stays waiting, with no access.
- **Waiting accounts have no cap:** each is a row, two ledger entries and an argon2 hash. On a server reachable from the internet, set `FOURCE_SIGNUP=off` or have an Admin turn sign-up off.
- **Behind a proxy without `--forwarded-allow-ips`,** every client shares one budget, so anonymous sign-ups can use up everyone's sign-in attempts.

## Connecting the web app

The web app's `DataSource` ([web data contract](web-data-contract.md)) moves to the server call by call ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md)). A dev build takes `currentUser`, `signIn` and `signOut` from the server today; `setupStatus` answers no first account there, `signUp` and `createFirstAccount` refuse, and the users screens, with the access roles of [WP-UI-15](frontend.md#wp-ui-15-part-1-users-and-their-access-roles), run on stand-in data. For accounts:

| `DataSource` call | Endpoint and what differs |
| --- | --- |
| `currentUser`, `signIn`, `signOut` | `GET /api/auth/session`, `POST /api/auth/signin` and `POST /api/auth/signout`: connected |
| `setupStatus()` | `GET /api/setup`: `first_account`. Its `sign_up` says whether to show the sign-up link, which the call doesn't carry yet |
| `createFirstAccount(name, email, password)` | `POST /api/setup`, which also needs the [setup code](identity.md#the-setup-code). The call takes no code, so it needs a `code` parameter and the first-run form a field for it |
| `signUp(name, email, password)` | `POST /api/auth/signup` |
| `listUsers()`, `listAccess()` | `GET /api/admin/users`, the signed-in Admin first. The server has no groups, avatar or last-activity time, and `last_signin_at` is null until the person's first sign-in |
| `setAccessRoles(id, roles)` | `PATCH /api/admin/users/{id}` with `roles`. It answers with the person and `ledger`, the `config.change` entry's number, or `null` when nothing was written ([the answer](#the-role-changes-answer)) |
| `setLocked`, `addUser`, `updateUser`, `deleteUser`, `restoreUser` | no endpoint yet |
| none yet | `GET` and `PATCH /api/admin/settings`, the Admin's [sign-up switch](identity.md#the-sign-up-switch) |

- **A person with no role is waiting:** the web's `role` is then `pending`, where the server source now answers `user`. Such a person gets 403 `approval_pending` from everything but the session and sign-out, so the app shows its waiting page.
- **Role names** are the server's `Admin`, `Author`, `Reviewer`, `Viewer`, `Auditor`, `Pack Author`, `Pack Approver` and `Skill Approver`; the web's `AccessRole` has each in lower case with a hyphen. `is_active` false is the web's `locked`.
- **Writes need the CSRF header** ([cookies](#cookies-and-csrf)), `setAccessRoles` and the sign-up switch too.
- **Browser tests** of the first-run form take the code from `uv run fource-server setup-code`, which prints it alone.
- **Behind the dev proxy** every request comes from one address and shares one budget, so a throwaway test server may need a higher `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`.

## Decisions

[ADR-0038](../adr/0038-signed-tokens-for-sign-in.md) (tokens, cookies, CSRF, revocation), [ADR-0035](../adr/0035-frontend-foundations.md) (one origin, generated types), [ADR-0014](../adr/0014-ledger-with-signed-checkpoints.md) (the ledger commands), [ADR-0026](../adr/0026-redis-for-live-state.md) (the sign-in rate limit, Redis in health), [ADR-0040](../adr/0040-job-queue-on-postgresql.md) (the worker command), [ADR-0044](../adr/0044-file-storage-behind-one-interface.md) (the file store in health, `migrate` and the worker), [ADR-0048](../adr/0048-managing-accounts.md) (setup, sign-up, the role guard, `approval_pending`, and `forbidden` with its `role` key), [ADR-0045](../adr/0045-model-gateway.md) (the model server in health, the `models` command, the model list and the model codes), [ADR-0049](../adr/0049-ingest-and-malware-scanning.md) (collections and who may change one), [ADR-0051](../adr/0051-chats-and-runs-first-as-direct-answers.md) (proposed, nothing of it built: the routes for chats and runs). The frontend side of the agreement: [frontend](frontend.md).
