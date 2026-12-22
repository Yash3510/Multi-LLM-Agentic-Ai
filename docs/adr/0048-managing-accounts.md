---
title: "Managing accounts"
type: adr
status: planned
owner: R1
updated: 2026-12-22
covers: []
tags: [4ce, adr]
number: 48
decision_status: proposed
superseded_by: null
---

# ADR-0048: Managing accounts

## Context

Admins need to manage accounts over the API: see everyone in the organisation, add people, give and take access roles, stop someone signing in, and set a new password; anyone needs to change their own password. The People screens are built on stand-in data and wait for this ([web data contract](../architecture/web-data-contract.md): `listAccess`, `setAccessRoles`, `setLocked`). Until now no endpoint checked a role: every signed-in person could call every endpoint ([identity](../architecture/identity.md)). Roles are read from the database on every request ([ADR-0038](0038-signed-tokens-for-sign-in.md)), and every action writes a ledger entry ([ADR-0039](0039-every-action-writes-a-ledger-entry.md)). The specification adds Skill Approver (§7.27) to the seven roles of §7.3.

## Decision

1. **A guard per role.** A route that needs a role depends on `requires(role)`, on top of `SignedIn`. It reads the person's roles from the database on that request and, without the role, answers 403 with the code `forbidden` before the route reads any data. Endpoints get their guard one at a time, with the work that builds each; there is no default role for the rest.
2. **The refusal names the role.** The error envelope gains a `role` key, on `forbidden` only: `{"error": {"code": "forbidden", "message": "This needs the Admin role.", "role": "Admin"}}`. No code is renamed; a key is added.
3. **Eight roles.** Skill Approver joins now. Holding it grants nothing yet beyond being held and shown.
4. **The people list.** `GET /api/admin/users` (Admin only) gives everyone in the organisation, the signed-in Admin first, then by email, sorted in Python so that both engines agree: id, email, display name, roles, `is_active`, `locked_until` (only while a lockout lasts), `last_signin_at` and `created_at`. Reading writes no ledger entry.
5. **The last sign-in** is a column, `users.last_signin_at` (migration `0008`), set by a successful sign-in in the transaction that writes its ledger entry. A database without the column answers sign-in with `setup_incomplete`.
6. **Changes an Admin makes** (the next branch, `wp/WP-ID-02-access`). Adding a person writes `identity.user.create` with the Admin as actor; the command line stays `system`. Changing a display name, roles or whether a person can sign in writes one `config.change` per field, with refs `user`, `field` and the new value. An Admin can clear a lockout early, which writes `config.change` too. The last Admin who can sign in can neither lose Admin nor be stopped from signing in (409 `last_admin`), checked so that two Admins demoting each other at once can't both succeed.
7. **People are never deleted.** An Admin stops them signing in instead; the ledger refers to people by id, and their history stays readable.
8. **Passwords** (the branch after, `wp/WP-ID-02-passwords`). A person changes their own with their current password, and a wrong current password counts toward the lockout like a failed sign-in; an Admin can set a new one for anyone. Either writes `identity.password.change` (ref `user`; the person or the Admin as actor; never the password). A change signs the person out everywhere: a token issued before `users.tokens_valid_after` (migration `0009`) is refused, and a person who changed their own password gets fresh cookies.
9. **The entry types in 6 and 8 are proposals** until the [ledger](../architecture/ledger.md) page defines them, with the code that writes them.

## Alternatives considered

| Option | Why not |
| --- | --- |
| Guard every endpoint at once, with a default role | Which role an endpoint needs is part of the work that builds it; a default would guess, and a wrong guess locks people out or lets them in |
| Read the roles from the token | A role taken away would keep working until the token expired; ADR-0038 reads them from the database on every request |
| A separate 403 model for `forbidden` | Two envelopes for one status, so clients would read 403s two ways; an optional key keeps one envelope |
| Sort the people list in the database | PostgreSQL's collation can order punctuation differently from SQLite's, so the engines would disagree |
| Delete people | The ledger keeps their ids for good; deleting an account would leave entries that point at no one |
| Keep tokens valid after a password change | A stolen token would outlive the change meant to stop it; the identity page listed this gap |

## Consequences

- Built on `wp/WP-ID-02-people`: points 1 to 5. Points 6 to 8 come with the next two branches, each on top of the last.
- Every other endpoint still needs only a sign-in. A new endpoint decides its role, or says why it needs none.
- After pulling, run `just migrate` (migration `0008`, and `0009` with the password branch).
- The frontend maps role names to its own slugs (`"Skill Approver"` to `skill-approver`) and `is_active` to its `locked`; moving the People screens to the server is the frontend's work ([ADR-0046](0046-connect-screens-to-the-server-one-at-a-time.md)).

## Status

Proposed on 2026-12-22. The owner approved the plan these decisions come from on 2026-12-22, with all seven of its proposed answers. To be accepted by R1.
