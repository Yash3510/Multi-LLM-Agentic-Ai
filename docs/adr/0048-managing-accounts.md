---
title: "Managing accounts"
type: adr
status: planned
owner: R1
updated: 2026-12-25
covers: []
tags: [4ce, adr]
number: 48
decision_status: proposed
superseded_by: null
---

# ADR-0048: Managing accounts

## Context

The web app signs in, keeps the session and signs out against the server ([ADR-0046](0046-connect-screens-to-the-server-one-at-a-time.md)). The server makes accounts only from the command line and checks no role, so every signed-in person can call every endpoint ([identity](../architecture/identity.md)). The web app's first-run and sign-up forms have nothing to call, and its People screens run on stand-in data ([web data contract](../architecture/web-data-contract.md): `listAccess`, `setAccessRoles`). The project lead asked for the backend pieces on 2026-11-17: a fresh server set up from the browser, but only by someone who can read its console; sign-up by anyone who can reach the server; an Admin approving each account with the roles it needs, from the command line or the people list; and the server keeping a waiting account out of everything. Roles and the active flag are read from the database on every request ([ADR-0038](0038-signed-tokens-for-sign-in.md)), and every action writes a ledger entry ([ADR-0039](0039-every-action-writes-a-ledger-entry.md)). The specification adds Skill Approver (§7.27) to the seven roles of §7.3.

## Decision

1. **Identity is extended in place,** with no table of its own. Migration `0008` adds `users.last_signin_at`, set by a successful sign-in in the transaction that writes its ledger entry. The one new table is each organisation's settings, for the sign-up switch of point 5 (migration `0009`).
2. **The setup code** is the first 80 bits of HMAC-SHA256 over the organisation's id, keyed from `FOURCE_SECRET_KEY` under the context `4ce-setup-code-v1`, written as four groups of four characters of Crockford's base32. It is derived, never stored, the same in every process, and changes when the secret is rotated. Typed text is normalised (case, spaces, hyphens, O read as 0, I and L as 1) and compared in constant time. `fource-server serve` prints it once on the console while setup is open, and `fource-server setup-code` prints it alone.
3. **First-run setup.** While the organisation has no user at all, `POST /api/setup` makes the first account, an Admin, given the setup code, and signs the person in; `GET /api/setup` says whether setup is open and whether to offer sign-up. A wrong code is `setup_code_wrong` and writes `identity.setup.refused`. Once any user exists, setup answers `setup_done`.
4. **One lock per organisation** (`lock_org`): a transaction-scoped advisory lock on PostgreSQL, whose app role can only read `orgs`, and on SQLite a write that touches no row, taken before the check. Setup, `create-user` and role changes hold it, so of two setups at once one wins, and two Admins changing each other's roles take turns.
5. **Sign-up with approval.** `POST /api/auth/signup` makes an account with no role, which is waiting, and signs it in. It is refused when `FOURCE_SIGNUP` is `off` (`signup_closed`), while setup is open (`setup_needed`) and for a taken email (`email_taken`); each refusal writes `identity.signup.refused`. `FOURCE_SIGNUP` is `approval` by default. The owner confirmed this default on 2026-12-23 and asked that an Admin can also turn sign-up off from the app; a later branch of this stack adds that switch, kept in a settings table per organisation (migration `0009`), which an Admin reads and changes with `GET` and `PATCH /api/admin/settings`, each change recorded as `config.change`. Sign-up will then need both `FOURCE_SIGNUP=approval` and the Admin's switch, so the server's `off` always wins. The owner approved both on 2026-12-25.
6. **Every signed-in endpoint but the session and sign-out needs an approved account.** A waiting account gets 403 `approval_pending`. A route that needs a role depends on `requires(role)`, which answers 403 `forbidden` without it and names the role in a `role` key; the error envelope carries that key on `forbidden` only. A refusal comes before the route reads any data, and writes no entry. A test walks the app's routes, so a new endpoint can't skip the check.
7. **Eight roles.** Skill Approver joins the seven. Holding it grants nothing yet beyond being held and shown.
8. **The people list.** `GET /api/admin/users` (Admin) gives everyone in the organisation, the signed-in Admin first, then by email, sorted in Python so that both engines agree: id, organisation, email, display name, roles, `is_active`, `locked_until` (only while a lockout lasts), `last_signin_at` and `created_at`. Reading it writes no entry.
9. **Role changes, from the people list or the command line.** `PATCH /api/admin/users/{id}` with `roles` (Admin) and `fource-server approve-user` go through one function, under the organisation lock. It keeps each role once, in the eight's order, re-reads the acting Admin under the lock, and refuses a change that would leave no active Admin (409 `last_admin`). The Admin picks among all eight roles each time. Each change writes `config.change`, with refs `user`, `field` (`roles`) and the new value.
10. **One budget per client address** for sign-in, setup and sign-up: `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE`, under one key. Over the limit all three say "Too many attempts from this address. Try again in a minute.", the one wording the approved design gave them; when the limit can't be checked, each says what is paused.
11. **Taking over a waiting account.** `fource-server create-user <email> --replace-waiting` gives an account that is still waiting to the person its email belongs to: the new password, the roles, the name given (or none), the lockout cleared, and able to sign in. Every session it had ends at once: each token carries the user's token version (migration `0010`), a takeover raises it, and a token whose version differs is refused. Nor can a sign-in that races it put the old password back: a sign-in that re-hashes an out-of-date hash writes the new one only while the stored hash is still the one it checked. It writes `identity.user.replace`. An account with a role is never taken over.
12. **People are never deleted.** A waiting account can't be declined yet; it stays waiting, with no access.
13. **The entry types `identity.setup.refused`, `identity.signup.refused`, `identity.user.replace` and `config.change` are proposals** until the [ledger](../architecture/ledger.md) page defines them, each with the code that writes it.

## Alternatives considered

| Option | Why not |
| --- | --- |
| A separate accounts package with a requests table, invitations and a decline flow | It duplicates users and roles, and is far more than this step needs |
| The command line only, with no setup from the browser and no sign-up | The project lead asked for both |
| A first-run form with no code | Whoever reaches a fresh server first would take it over |
| A random setup code, stored | It needs a table or a file and a way to clear it; the derived code needs neither, and every process agrees on it |
| A lock on the organisation's row | The app role has only `SELECT` on `orgs` on PostgreSQL |
| A default role for endpoints not built yet | Which role an endpoint needs is part of the work that builds it; a default would guess, and a wrong guess locks people out or lets them in |
| Read the roles from the token | A role taken away would keep working until the token expired; ADR-0038 reads them from the database on every request |
| A separate 403 model for `forbidden` | Two envelopes for one status, so clients would read 403s two ways; an optional key keeps one envelope |
| Sort the people list in the database | PostgreSQL's collation can order punctuation differently from SQLite's, so the engines would disagree |
| End a taken-over account's sessions by revoking the tokens its ledger entries name | It misses a sign-in that races the takeover, a revocation can lapse when the token lifetime is lowered, and it scans the organisation's whole ledger under the lock |
| A cut-off time per user instead of a version | A token's issue time has whole seconds only, so a cut-off can't tell a fresh token from an older one of the same second; and a sign-in that read the old password just before the change would still get a token issued after it |
| Delete people | The ledger keeps their ids for good; deleting an account would leave entries that point at no one |

## Consequences

- **Sign-up reveals that an email has an account** (`email_taken`), as a lockout already does; the per-address limit bounds how fast anyone can probe.
- **Whoever can read the server's console output** (the systemd journal, `docker logs`) can set up a fresh server, and the code stays valid until setup is done; those readers are expected to be its operators.
- **Nothing checks an email.** An Admin confirms out of band who asked before approving; when someone took a colleague's email, the operator takes the account over for the real person.
- **Waiting accounts have no cap.** Each sign-up is a row, two permanent ledger entries and an argon2 hash; on a server reachable from the internet, set `FOURCE_SIGNUP=off`.
- **Existing installs start accepting sign-up requests** after upgrading, unless they set `FOURCE_SIGNUP=off`.
- **Behind a proxy without `--forwarded-allow-ips`,** every client shares one budget, so anonymous sign-ups can use up everyone's sign-in attempts, as sign-in alone already could.
- **After migration `0010` everyone signs in again once:** earlier tokens carry no version.
- **Built in steps,** one branch each, for the owner to merge in order; each branch's [work log](../log/README.md) entry says which of these points it builds. After pulling, run `just migrate`.
- **Next, from the plan of 2026-12-22:** an Admin adding a person, changing a display name, stopping someone signing in and clearing a lockout early, and passwords (a person's own change, an Admin's reset), each signing the person out by raising the token version. Each adds its points here.
- **The web side** is the frontend owner's: the setup-code field, the waiting page, showing pending accounts, the eighth role and `forbidden`'s role. The frontend maps role names to its slugs (`"Skill Approver"` to `skill-approver`) and `is_active` to its `locked`.

## Status

Proposed on 2026-12-23. It brings together the accounts design the project lead approved on 2026-11-22, after answering its questions on 2026-11-17 and 2026-11-20, built in November and never merged, and the plan the owner approved on 2026-12-22. It replaces an unmerged draft of the same number and title, written on 2026-12-22, and takes in its points, with the token version in place of that draft's cut-off time. On 2026-12-25 the owner approved what in it was new: the token version of point 11, where the plan had a cut-off time per user (`users.tokens_valid_after`); three details of the takeover in point 11: a re-hash written only while the stored hash is still the one checked (added after a review), the name set to the one given or none, where November kept the old name, and the account made able to sign in, which November left as it was; and the sign-up switch of point 5, kept in a settings table per organisation, with the server's `off` always winning. For point 10 the owner chose the approved design's one wording for sign-in, setup and sign-up, where this record had proposed that sign-in keep its own messages. Still approved by no one: building the work as a stack of branches, where the plan had three (people, access, passwords). To be accepted by R1, and by the frontend owner (R3) for the calls the web app connects to.
