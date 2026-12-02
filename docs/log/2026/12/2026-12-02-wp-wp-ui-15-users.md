---
title: "apps/web: users and their access roles"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-02
branch: wp/WP-UI-15-users
pr: null
work_package: WP-UI-15
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: users and their access roles

## What changed

- **Access roles in the contract** ([WP-UI-15, part 1](../../../architecture/frontend.md#wp-ui-15-part-1-users-and-their-access-roles)): `AccessRole`, the plan's eight (§7.3), and `UserAccess`, a person's roles, groups, last sign-in and lock. `listAccess()` lists everyone. `setAccessRoles(id, roles)` and `setLocked(id, locked)` give back the person and the `config.change` ledger entry written. Taking Admin from the last unlocked Admin, or locking them, is refused, saying why. Until changed, a person's roles start from their account's role (an admin is an Admin, a user an Author).
- **An Access roles tab on People** (`/admin/users/access`), beside Overview and Groups:
  - the people as a table at default density: name and email, access roles, groups, last sign-in, whether they can sign in;
  - Edit roles opens a dialog of the eight roles;
  - Lock and Unlock ask first, naming the ledger entry;
  - the entry written, or the refusal's reason, shows above the table.
- **The pack detail's stack** is merged in, with the sovereignty store's pause in hidden tabs.

## Why

Step 11 of the build order (web-screens.md, `/admin/users`: "give them access roles and groups"), its first part: the demo needs a second person with a role of their own for maker-checker. The owner agreed on 2026-12-02 to build steps 11 and 12 as UI on the fake source, with no change to sign-in or to the session's role checks. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | access roles and locks in the contract and the fake |
| `apps/web/src/lib/ui/components/AccessList.svelte`, `access-list.test.ts`, `src/routes/admin/users/[tab]/` (`+page.ts`, `+page.svelte`), `e2e/users.spec.ts` | the tab and its tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-13-pack-detail` at `07574c7`). Tests first, each failing before its change:

- `fake.test.ts`, each person's access starting from their account's role, a group's name, and roles and locks set with entries 1043 and 1044, the last unlocked Admin kept: failed (no `listAccess`), then `src/lib/data/` 96 passed.
- `access-list.test.ts`, each column, roles saved from the dialog with the entry, and a lock asked for, done, then refused for the last unlocked Admin: failed (no component), then 3 passed. With the People and Groups tests, 22 passed; svelte-check 1523 files, 0 errors, 0 warnings; ESLint and the design lint clean.
- `e2e/users.spec.ts`, from People to Access roles and giving a person the Reviewer role: failed on the stack without this work (`07574c7`, no Access roles tab), then with the packs' and icons' tests 12 passed on desktop and tablet.
- Looked at on the dev server, light and dark, with the roles dialog open.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Access roles sit beside the account's role (`admin`, `user`, `pending`) rather than replacing it: sign-in and the admin pages' guard read the account's role, and the owner's go-ahead was for UI that changes neither. Changing a person's access roles doesn't change what they can reach yet.
- A third tab rather than new columns in Overview: Overview is the earlier shell's people list, with its own role chip and actions, and its tests stay as they are.
- The last unlocked Admin is kept for both changes, losing the role and being locked, so the workspace always has someone who can administer it. The fake writes each change to its admin trail as well as numbering a `config.change` entry.
- The fake keeps no sign-ins, so a person's last activity stands in for their last sign-in.

## Known limits and follow-ups

- The packs' names for the roles and the read-only map of each active pack's role names onto the core roles come in part 2.
- The session doesn't carry access roles, so the shell doesn't filter its destinations by them; that waits for the accounts backend (WP-ID-02).
- No empty, loading or error states yet.
