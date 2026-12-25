# fource-identity

Users, passwords, sign-in tokens, lockout and roles: the roles, the sign-in errors, argon2id password hashing, signed tokens, the user and revoked-token tables, and sign-in, lockout and sign-out on top of them.

**Owner:** R1 · **Decisions:** [ADR-0038](../../docs/adr/0038-signed-tokens-for-sign-in.md), [ADR-0039](../../docs/adr/0039-every-action-writes-a-ledger-entry.md), [ADR-0048](../../docs/adr/0048-managing-accounts.md) (proposed)

## Public API

| Name | What it is |
| --- | --- |
| `Role` | The eight roles: Admin, Author, Reviewer, Viewer, Auditor, Pack Author, Pack Approver, Skill Approver |
| `InvalidCredentials`, `AccountLocked`, `NotAuthenticated`, `WeakPassword`, `InvalidEmail`, `InvalidDisplayName`, `EmailTaken`, `SetupDone`, `SetupCodeWrong`, `SetupNeeded`, `SignupClosed`, `Forbidden`, `LastAdmin`, `UserNotFound` | The errors a sign-in, a password, setup, sign-up or a role change can raise (the server's role guard raises `Forbidden` too), each with its code and HTTP status |
| `hash_password(password)` | An argon2id hash; refuses a password outside `MIN_PASSWORD_LENGTH` to `MAX_PASSWORD_LENGTH` characters (12 to 1024) before hashing anything |
| `verify_password(stored, password)` | True only when the password matches; a damaged hash is simply false |
| `needs_rehash(stored)` | True when a stored hash uses older parameters than today's |
| `issue_token(user_id=, org_id=, version=, secret=, ttl=)` | A signed HS256 token and its payload (`user_id`, `org_id`, `token_id`, `expires_at`, `version`: the user's token version) |
| `read_token(token, secret)` | The payload of a valid token; expired, forged, unsigned, other-key, incomplete and mistyped tokens all raise `NotAuthenticated` |
| `User`, `RevokedToken` | The `users` and `revoked_tokens` tables, both confined to one organisation. A user has `email`, `display_name`, `password_hash`, `roles`, `is_active`, `failed_signins`, `locked_until`, `last_signin_at` (null until the first sign-in after migration 0008) and `token_version` (migration 0010); a revoked token has `token_id` and `expires_at` |
| `OrgSettings`, `Signup` | The `org_settings` table (migration 0009), confined to one organisation: at most one row each, made the first time an Admin changes a setting; today `signup`, `approval` or `off` (`Signup`) |
| `create_user(session, email=, password=, roles=, display_name=, actor=, via=)` | Adds a user; its `identity.user.create` entry names `actor` (`system` by default; `None` for the new user, who made their own account) and, when given, the ref `via`. The email is trimmed and lower-cased, so it is unique whatever its case; raises `InvalidEmail` (also for an email over 320 characters or one the database cannot hold), `InvalidDisplayName` (over 200 characters or not storable; code `validation_failed`), `EmailTaken` (also when another insert took the email after the check: the session is then rolled back) or `WeakPassword`, and `ValueError` for a role that does not exist |
| `add_user(session, email=, password=, roles=, display_name=, replace_waiting=)` | What `create-user` does, under the organisation lock: `create_user`, or with `replace_waiting` the takeover of the email's account while it is waiting (no role): the new password, roles and name, the lockout cleared, able to sign in, the token version raised and `identity.user.replace` written. An account with a role raises `EmailTaken`. Returns the user and whether it was taken over |
| `list_users(session)` | Everyone in the session's organisation, active or not, by email; sorted in Python, so SQLite and PostgreSQL give the same order |
| `user_by_email(session, email)` | The user of the session's organisation with this email, matched as sign-in matches it (trimmed, lower-cased), or None |
| `set_roles(session, user_id, roles, *, by)` | Sets a person's roles, each once in the eight's order, under the organisation lock, and writes `config.change` unless they already hold exactly those. `by`, read again under the lock, must still be an active Admin (`Forbidden`), or is None from the command line, recorded as `system`; the person must be in the organisation (`UserNotFound`); and an active Admin must be left (`LastAdmin`), which taking the role from a deactivated Admin never risks. Returns the person and the number (`seq`) of the `config.change` entry it wrote, or None when it wrote none |
| `org_signup(session)` | The organisation's sign-up switch: `approval` until an Admin turns it `off`. Sign-up needs it and `FOURCE_SIGNUP` both to be `approval` |
| `set_signup(session, value, *, by)` | Sets the switch under the organisation lock and writes `config.change` (refs `field` and `value`) unless it already has that value. `by`, read again under the lock, must still be an active Admin (`Forbidden`) |
| `start_session(session, user, secret=, ttl=)` | Signs a user in without a password, for someone who has just made their account: the token, `last_signin_at` and the `identity.signin.success` entry, as `sign_in` ends |
| `setup_code(secret, org_id)`, `setup_code_matches(entered, secret, org_id)` | The organisation's setup code (`XXXX-XXXX-XXXX-XXXX`, Crockford's base32, derived from `FOURCE_SECRET_KEY`), and whether typed text is that code once spaces, hyphens (-), case and the look-alikes O, I and L are forgiven |
| `setup_open(session)`, `set_up(session, code=, email=, password=, display_name=, secret=, ttl=, address=)` | Whether the organisation has no user yet; and making its first user, an Admin, signed in, under the organisation lock (`SetupDone` once any user exists, `SetupCodeWrong` with an `identity.setup.refused` entry, committed before the error) |
| `sign_up(session, email=, password=, display_name=, secret=, ttl=, address=, allowed=)` | Makes an account with no role, waiting for approval, and signs its owner in; refused, with an `identity.signup.refused` entry committed first, when `allowed` is false or the organisation's switch is off (`SignupClosed`), while setup is open (`SetupNeeded`) or when the email is taken (`EmailTaken`) |
| `sign_in(session, email=, password=, secret=, ttl=)` | Returns `SignedIn` (the user and a token). An unknown or deactivated user and a wrong password raise the same `InvalidCredentials`, and an unknown email spends the same hashing time as a real attempt. `MAX_FAILED_SIGNINS` (5) wrong passwords lock the account for `LOCK_DURATION` (15 minutes), during which even the right password raises `AccountLocked`; the database adds each failure itself, so guesses sent together can't overwrite each other's count, and the count is committed before the error is raised, so it survives. A success clears the count, keeps its time as `last_signin_at` and upgrades an out-of-date password hash, unless the stored hash has changed since it was checked |
| `unknown_email_digest(email, secret)` | The 64-character hex keyed hash the ledger keeps of an unknown sign-in email; the address is normalised as the sign-in lookup does |
| `record_throttled(session, *, address, secret, limit, until)`, `client_address_digest(address, secret)` | The ledger entry `identity.signin.throttled`, written once per throttle window; there, and in `identity.setup.refused` and `identity.signup.refused`, the client address is kept only as a keyed hash ([ADR-0026](../../docs/adr/0026-redis-for-live-state.md)) |
| `authenticate(session, payload)` | The active user a token belongs to, read from the database on every call; a revoked token, a token of another version than the user's, a missing or deactivated user and a token from another organisation raise `NotAuthenticated` |
| `sign_out(session, payload)` | Revokes the token until it would have expired anyway, and forgets revocations that have expired. Signing out a token that is already revoked, even by two requests at once, is not an error |

**Ledger.** Each of `create_user`, a takeover, `sign_in` (success, every failure, the lockout) and `sign_out` writes its entry ([ADR-0039](../../docs/adr/0039-every-action-writes-a-ledger-entry.md)) in the caller's session, so it is committed with the action. A failed sign-in commits its entry before raising. An unknown email is recorded only as `unknown_email_digest(email, secret)`: an HMAC-SHA256 of the normalised address under a key derived from `FOURCE_SECRET_KEY`, so someone holding the secret can confirm an address and someone with only the ledger cannot. Rotating the secret means older digests can no longer be confirmed.

## Tests

```
uv run pytest core/identity
```
