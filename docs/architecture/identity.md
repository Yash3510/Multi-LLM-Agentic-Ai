---
title: Identity
type: architecture
status: active
owner: R1
updated: 2027-01-02
covers:
  - core/identity/
tags: [4ce, architecture, identity, security]
---

# Identity

Who a person is and how they prove it: users, passwords, lockout, signed tokens and sign-out. The code is [`core/identity`](../../core/identity/README.md); the HTTP side is the [API](api.md). Every signed-in endpoint but the session and sign-out needs an approved account, one with at least one role, and a route that needs a role says so with the server's guard, `requires(role)`, or `requires_any(*roles)` when any of several roles will do ([API](api.md#roles-and-the-guard)); the people list, for Admins, is the first that does.

## Users and roles

- A **user** belongs to one organisation. Email is unique per organisation, stored trimmed and lower-case, at most 320 characters. The display name is plain text of up to 200 characters.
- Text the database can't hold (a NUL, a lone surrogate) is refused before it reaches the database.
- **Eight roles:** Admin, Author, Reviewer, Viewer, Auditor, Pack Author, Pack Approver and Skill Approver (master plan §7.27; holding it grants nothing yet). A user holds a list of them. These are *user* roles; agent roles are a different list ([frontend](frontend.md#user-roles-and-agent-roles-are-different-lists)).
- **Roles and the active flag are read from the database on every request,** so a change applies at once, whatever the token says (ADR-0038), and the guard reads them the same way. An inactive user cannot sign in.
- **People are never deleted,** and a waiting account can't be declined yet: it stays waiting, with no access ([ADR-0048](../adr/0048-managing-accounts.md), point 12).
- **`last_signin_at`** is the time of the user's last successful sign-in (UTC), set by every one. It is null until the first sign-in after migration `0008`, so a user from before the upgrade starts at null; their earlier sign-ins are in the ledger.
- **`list_users(session)`** gives everyone in the session's organisation, active or not, by email, sorted in Python so SQLite and PostgreSQL agree whatever their collation; the people list shows it to Admins, the signed-in Admin first ([API](api.md#endpoints)).

## Passwords

- **argon2id** with the library's current parameters (`argon2-cffi`). A hash is re-made at sign-in when the parameters have moved on, and written only while the stored hash is still the one sign-in checked, so a sign-in racing a [takeover](#taking-over-a-waiting-account) can't put the old password back.
- **Length: 12 to 1024 characters** when a password is set (`weak_password`, 422). Sign-in accepts 1 to 1024 characters in the request; a longer one is a `validation_failed`.
- No other composition rules.

## Lockout

- **5 failed sign-ins lock the account for 15 minutes.** The failure is counted in the database in one statement, so guesses sent together can't overwrite each other's count. A success resets the count.
- **An unknown email, an inactive user and a wrong password give the same error,** `invalid_credentials`, and the same main cost: both run one argon2 verification (for an unknown email, against a real hash), so timing reveals nothing. A wrong password also counts the failure (an UPDATE and a commit), and every failure writes a [ledger](#ledger) entry that is committed before the error is raised.
- **Sign-ins are also limited per client address, before the password check,** with setups and sign-ups on the same count: over `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE` the answer is 429 `rate_limited`, and when the limit can't be checked it is 503 `rate_limit_unavailable` ([live state](live.md#the-sign-in-rate-limit)). The lockout is unchanged and applies to every attempt let through. Behind a proxy without `--forwarded-allow-ips` every client shares one count, so anonymous sign-ups can use up everyone's sign-in attempts.
- **A locked account answers `423 account_locked` before the password is checked,** even for the right password. This reveals that the account exists and is locked: a known trade-off, recorded in [ADR-0038](../adr/0038-signed-tokens-for-sign-in.md#consequences).

## Tokens

- **HS256 JWT,** signed with `FOURCE_SECRET_KEY`. Verification accepts HS256 only.
- **Fields, all required:** `sub` (user id), `org` (organisation id), `jti` (token id), `iat`, `exp` and `ver` (the user's token version, a whole number). A token with a missing or non-text id, or a missing or mistyped version, is refused.
- **Token version:** each user has `token_version`, 0 until it is raised (migration `0010`). A token carries the version it was issued at, and `authenticate` refuses one that differs from the user's, as it refuses a revoked one, so raising the version ends every session of the account at once. A [takeover](#taking-over-a-waiting-account) raises it. A token from before `0010` carries none, so everyone signs in again once after that upgrade.
- **Lifetime:** `FOURCE_TOKEN_TTL_MINUTES`, 480 (8 hours) by default.
- **Revocation:** signing out stores the `jti` until the token's expiry; an expired record is deleted at the next sign-out. A revoked token is `not_authenticated`. The service function `sign_out` is idempotent (revoking an already revoked token does nothing), but over HTTP a second sign-out carries a revoked token and answers 401 `not_authenticated` ([API](api.md#endpoints)).
- **Any failure to read a token** (expired, forged, other key, wrong algorithm, bad fields) is `not_authenticated` (401, "Sign in again.").
- Rotating `FOURCE_SECRET_KEY` signs everyone out.
- **Not done yet:** there is no password-change or reset feature; the only thing that changes a password and ends the account's sessions is a [takeover](#taking-over-a-waiting-account).

## Browsers: cookies and CSRF

The server puts the token in an HttpOnly cookie and a second, readable cookie for CSRF; scripts send `Authorization: Bearer` instead. **The rule:** a request authenticated by the cookie, with a method other than GET, HEAD or OPTIONS, must send `X-CSRF-Token` equal to the `fource_csrf` cookie, or it is `csrf_failed`. A bearer request needs no CSRF token, because a cross-site page can't set that header. Names, flags and examples are in the [API](api.md#cookies-and-csrf).

## Creating users

`create_user(session, email=, password=, roles=, display_name=, actor=, via=)` validates, hashes and adds the user in the session's organisation. `actor` is who its ledger entry names: `system` (the default, the command line) or, with `None`, the new user themselves; `via`, when given, is kept as the ref `via`. The email is checked before the insert, and two inserts of one email at once are caught by the unique constraint: the one that loses rolls its session back and raises `email_taken` too. `start_session(session, user, secret=, ttl=)` signs in a user who has just made their account, without checking a password: it issues the token, sets `last_signin_at` and writes `identity.signin.success`, as every sign-in ends. From the command line, `fource-server create-user <email> --role Admin [--name …]` asks for the password twice and calls `add_user`, which holds the [organisation lock](database.md#organisation-sessions) as setup does, so a command-line first account and a browser setup take turns ([API](api.md#running-it)). People can also ask for an account themselves ([signing up](#signing-up)).

## The setup code

`setup_code(secret, org_id)` is the code that setting up a fresh server asks for ([below](#setting-up-a-fresh-server)): the first 80 bits of HMAC-SHA256 over the organisation's id (its text form), under a key that is the HMAC-SHA256 of `FOURCE_SECRET_KEY` over the context `4ce-setup-code-v1`, written as four groups of four characters of Crockford's base32 (`0123456789ABCDEFGHJKMNPQRSTVWXYZ`, no I, L, O or U), such as `7KQ2-M9XD-…`. Every process of an installation derives the same code and nothing is stored; rotating the secret changes it. `setup_code_matches(entered, secret, org_id)` normalises what was typed first (every space and hyphen (-) dropped, upper-cased, O read as 0, I and L as 1), so a code copied by hand still works, then compares in constant time; no text makes it raise.

The code is shown in two places, and never through logging: `fource-server serve` prints it on the console once, before it starts, while setup is open, and `fource-server setup-code` prints it alone ([API](api.md#running-it)). **Known limit:** whoever can read the server's console output (the systemd journal, `docker logs`) can set up a fresh server, so those readers are expected to be its operators, and the code works until setup is done.

## Setting up a fresh server

- **Setup is open while the organisation has no user at all,** active or not (`setup_open(session)`). It closes for good once any user exists, made by setup or by `fource-server create-user`.
- **`set_up(session, code=, email=, password=, display_name=, secret=, ttl=, address=)`** makes the first user, with the role Admin, and signs them in as `start_session` does. It takes the [organisation lock](database.md#organisation-sessions) first, so of two setups at once one makes the admin and the other gets `setup_done` (409).
- `POST /api/setup` calls it, and `GET /api/setup` answers `setup_open` as `first_account` ([API](api.md#endpoints)).
- Setup closed: `setup_done`, whatever the code. A wrong code: `setup_code_wrong` (403), and an `identity.setup.refused` entry with only the keyed hash of the client address, committed before the error is raised. A weak password or an invalid email leaves setup open and records nothing.

## Signing up

- **`sign_up(session, email=, password=, display_name=, secret=, ttl=, address=, allowed=)`** makes an account with no role, waiting for an admin to approve it, and signs its owner in as `start_session` does. `allowed` says whether the server takes sign-ups: `FOURCE_SIGNUP` is `approval` (the default) or `off`. The organisation's own [switch](#the-sign-up-switch) must be on too. `POST /api/auth/signup` calls it ([API](api.md#endpoints)). Until an Admin gives it a role, of the signed-in endpoints the account can only read its own session and sign out: every other one answers `approval_pending` ([API](api.md#roles-and-the-guard)).
- **Refused, in this order:** sign-up off, by the server or the organisation's switch (`signup_closed`, 403); setup still open (`setup_needed`, 409), so sign-up never makes the first account; the email taken (`email_taken`, 409, also when two sign-ups with one email race past the check). Each writes `identity.signup.refused`, committed before the error is raised. A weak password or an invalid email records nothing.
- **Known limits.** Sign-up reveals that an email has an account (`email_taken`), as a lockout already does; the per-address limit bounds how fast each address can probe. Nothing checks that the email is the person's: an admin confirms out of band who asked before approving, and the operator can give a waiting account to the person its email belongs to ([taking over a waiting account](#taking-over-a-waiting-account)). Waiting accounts have no cap: each is a row, two ledger entries and an argon2 hash, so on a server reachable from the internet set `FOURCE_SIGNUP=off`, or have an Admin turn sign-up off.

## The sign-up switch

- **Each organisation has its own,** kept in `org_settings`: one row, made the first time an Admin changes a setting (migration `0009`, [database](database.md#migrations)). `org_signup(session)` reads it: `approval` until an Admin turns it `off`. Sign-up needs it and `FOURCE_SIGNUP` both to be `approval`, so the server's `off` always wins ([ADR-0048](../adr/0048-managing-accounts.md), point 5).
- **`set_signup(session, value, *, by)`** sets it for the Admin `by`, under the [organisation lock](database.md#organisation-sessions). Once the lock is held, `by` is read again and must still be an active Admin (`forbidden`, 403), and the switch is read afresh, so of two changes at once the second waits and then sees the first's. `GET` and `PATCH /api/admin/settings` call these ([API](api.md#endpoints)).
- **Recorded as `config.change`** ([below](#ledger)), unless the switch already has that value, which writes nothing.

## Taking over a waiting account

- **When someone signed up under a colleague's email,** the server's operator gives that account to the person the email belongs to: `fource-server create-user <email> --role … [--name …] --replace-waiting` ([API](api.md#running-it)). No endpoint does this.
- **`add_user(session, email=, password=, roles=, display_name=, replace_waiting=)`** is what `create-user` calls. It takes the [organisation lock](database.md#organisation-sessions) first, so an approval made a moment earlier is seen. Without `replace_waiting`, or for an email nobody has, it adds the user as `create_user` does. It returns the user and whether it was taken over.
- **A waiting account (no role), however it came to have none, is taken over:** it gets the new password, the roles given (each once, in the eight's order) and the name given, or none; its lockout is cleared and it is able to sign in; and its token version is raised, so every session it had ends at once. It keeps its id, and `identity.user.replace` is written.
- **An account with a role is never taken over** (`email_taken`: "That account already has a role, so it is never replaced."). A weak password or a name that is too long changes nothing.

## Changing roles

- **`set_roles(session, user_id, roles, *, by)`** sets a person's roles: any of the eight, each kept once in the eight's order, or none, which leaves the account waiting for approval as a new sign-up is. `by` is the Admin making the change: `PATCH /api/admin/users/{id}` calls it with the signed-in Admin ([API](api.md#endpoints)). From the command line it is None, as there is no Admin to check: `fource-server approve-user` finds the account by its email, as sign-in matches it ([API](api.md#running-it)). It returns the person and the number (`seq`) of the `config.change` entry it wrote, or None when it wrote none, which the API answers as `ledger` ([API](api.md#the-role-changes-answer)).
- **Under the [organisation lock](database.md#organisation-sessions),** so role changes take turns. Once the lock is held, the Admin making the change is read again and must still be an active Admin, and the person is read afresh: of two Admins taking each other's Admin role at once, the second is refused.
- **Refused, changing nothing:** the Admin making the change isn't an active Admin any more (`forbidden`, 403, naming the role, as the guard does); no such person in the organisation (`not_found`, 404); the change would leave no active Admin (`last_admin`, 409), where a deactivated Admin doesn't count, so taking the role from one is never refused for this. A role that isn't one of the eight raises `ValueError`; the API refuses it first, as `validation_failed`.
- **Recorded as `config.change`** ([below](#ledger)), unless the person already holds exactly those roles, which writes nothing.

## Ledger

Every identity action writes an entry in the organisation's [ledger](ledger.md), in the action's own transaction ([ADR-0039](../adr/0039-every-action-writes-a-ledger-entry.md)):

| Action | Type | Actor | Refs and hashes |
| --- | --- | --- | --- |
| a user is created | `identity.user.create` | `system`, or `user:<new id>` when the new user made their own account | `user`, `roles`; `via` when the caller names one (`setup` for the first admin, `signup` for a sign-up, whose `roles` is empty) |
| a waiting account is taken over (`create-user --replace-waiting`) | `identity.user.replace` | `system` | `user`, `roles` (the new ones, comma-joined), `via` = `command` |
| a wrong setup code | `identity.setup.refused` | `anonymous` | no refs; `inputs_sha256` the keyed hash of the client address (context `4ce-ledger-client-address-v1`) |
| a refused sign-up | `identity.signup.refused` | `anonymous` | `reason`: `signup_closed`, `setup_needed` or `email_taken`; `user` when the email belongs to an account; `inputs_sha256` the keyed hash of the client address (context `4ce-ledger-client-address-v1`) |
| a person's roles change | `config.change` | `user:<id>` of the Admin who changed them, or `system` from the command line (`fource-server approve-user`) | `user`, `field` (`roles`) and `value`: the new roles in the eight's order, separated by commas, empty for none |
| the organisation's sign-up switch changes | `config.change` | `user:<id>` of the Admin who changed it | `field` (`signup`) and `value` (`approval` or `off`); no `user` |
| a sign-in succeeds | `identity.signin.success` | `user:<id>` | `user`, `token` (the token's id) |
| a sign-in fails | `identity.signin.failure` | `anonymous` | `reason`: `unknown_email`, `inactive`, `wrong_password` or `locked`; `user` when the email is known; `inputs_sha256` the keyed hash of an unknown email (context `4ce-ledger-unknown-email-v1`) |
| the fifth failure locks the account | `identity.lockout` | `system` | `user`, `until` (UTC time) |
| a sign-out revokes a token | `identity.signout` | `user:<id>` | `user`, `token` |
| a client address first goes over the sign-in limit (sign-in, setup and sign-up count together) | `identity.signin.throttled` | `anonymous` | `limit`, `until` (UTC time); `inputs_sha256` the keyed hash of the client address (context `4ce-ledger-client-address-v1`), once per throttle window |

- **Failed sign-ins commit their entry before the error is raised,** so the record survives the rollback that follows an error. A sign-out that loses a race with another sign-out of the same token records nothing and succeeds, because the token is revoked; any other integrity error (a clash in the ledger, say) rolls the revocation back and is raised, so a sign-out never reports success for a token that still works. `sign_in` commits the session on every failure path, so call it in a session that holds nothing else.
- **No email address is stored.** The ledger can never be erased, so entries hold ids. For an unknown email, `inputs_sha256` holds a keyed hash: HMAC-SHA256 of the trimmed, lower-cased address, with a key derived from `FOURCE_SECRET_KEY` for this one purpose (the project lead's decision of 2026-10-24). Whoever holds the secret can confirm that an address was tried; whoever has only the ledger or an evidence pack cannot. **Rotating `FOURCE_SECRET_KEY` means older digests can no longer be confirmed;** the entries stay and the chain still verifies.

## Decisions

[ADR-0038](../adr/0038-signed-tokens-for-sign-in.md): signed tokens instead of server-side sessions, cookies, CSRF and revocation. [ADR-0039](../adr/0039-every-action-writes-a-ledger-entry.md): every action writes a ledger entry, and an unknown email is kept only as a keyed hash. [ADR-0026](../adr/0026-redis-for-live-state.md): the sign-in rate limit and its throttled entry. [ADR-0048](../adr/0048-managing-accounts.md) (proposed): managing accounts: the setup code, setup, sign-up, the role guard, Skill Approver, the people list, role changes and taking over a waiting account. Where the rows live: [database](database.md).
