---
title: "Pack system: the registry's routes"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-registry-routes
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [apps/server, docs]
tags: [4ce, log, packs]
---

# Pack system: the registry's routes

## What changed

The installed packs can now be read through the API, by any approved account whatever its role. The web app does not call these routes yet.

- **`GET /api/packs`** answers `{"packs", "may_activate"}`: the organisation's installed packs by id. `may_activate` is true for an Admin and a Pack Approver.
- **`GET /api/packs/{id}`** adds one pack's locales, minimum profile, hash, rule packs and installed versions. A pack the organisation does not have is 404 `pack_not_found`.
- **Before the pack tables exist,** both answer 503 `setup_incomplete`.

There is no route that installs, activates or retires a pack, and reading writes no ledger entry. The [API page](../../../architecture/api.md#packs) lists the fields.

## Why

WP-PK-02, the pack loader, eleventh branch, stacked on [`wp/WP-PK-02-registry`](2027-01-02-wp-wp-pk-02-registry.md) (`efa69caf`).

It builds the list and detail routes of D14 of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 13), in the shapes the web screens will read, over the reads of the branch below. The owner's answer 5 of 2026-12-27, that an Admin or a Pack Approver may activate and retire packs, is what `may_activate` reports. It is one constant, so that the activation route can be guarded by the same roles.

Where the build differs from the plan, or goes beyond it:

- **Two test commits and two feature commits,** not one of each, to keep them small. The two test commits still run over 100 changed lines: `5a94483b` (131 added) and `494ec37a` (96 added, 11 removed).
- **Tests the plan did not list:** a database without the pack tables, an unsigned pack and another organisation's packs.
- **The one-pack route declares 422** beside 401, 403, 404 and 503. Without it FastAPI adds its own 422 shape to the contract, which is not the error envelope.
- **`signed_at` stays text** in the contract, because the loader accepts a time with no seconds or offset.

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/routes/packs.py` | new: the two routes and their shapes |
| `apps/server/src/fource/server/main.py` | includes the router |
| `apps/server/tests/test_packs.py` | new: 11 cases |
| `core/packs/README.md` | what the package does now |
| `docs/architecture/api.md` | both routes, their fields and codes |
| `docs/architecture/packs.md` | the routes serve the registry |
| `docs/state.md` | installed packs can be read through the API |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building, on `apps/server/tests/test_packs.py` (SQLite):

| Test commit | Before the code | With it |
| --- | --- | --- |
| `5a94483b` (the list) | 6 failed: no route, 404 | 6 passed (`ddac4baa`) |
| `494ec37a` (one pack, the contract) | 6 failed, 4 passed | 10 passed (`060ec13c`) |

Broken on purpose, then restored:

| What was broken | What failed |
| --- | --- |
| `may_activate` true for an Admin only | the Pack Approver's list case |
| `migrated()` removed | the `setup_incomplete` test |
| the author's signature not allowed to be missing | the unsigned-pack test |
| 422 removed from the one-pack route's declared errors | the contract test |
| both routes reading outside the signed-in organisation | the other-organisation test, alone of 11 |
| only the one-pack route doing so | the other-organisation test |

A review before pushing read all 401 changed lines, found no bug and raised three small points. No test showed that another organisation's packs stay hidden: one was added (`3b25e88b`), and the last two rows above are how it was shown to fail. The API page did not say the pack routes answer `setup_incomplete` before their tables exist: it does now (`7891e9f4`). The two test commits over the size guide are named above; no commit was rewritten for it.

**The full check and the PostgreSQL tests** first ran on `1dac3f62c13befabb8ae531fb856ae332fd24e88`, this branch's code before it was moved (below), on Windows 11. The recipes of `just check`, one at a time:

- `lint`: 455 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality` and `secrets` pass.
- `docs`: failed on one line only, `docs/state.md: last updated 8 days ago; update it at least weekly`.
- `licences`: 89 components checked, 224 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1795 passed, 127 deselected in 804 s.
- `web-e2e`: 101 passed.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.

The PostgreSQL tests, against a local server, ran twice:

| Run | Result |
| --- | --- |
| First | 1 failed, 64 passed, 1857 deselected in 96 s |
| Again | 65 passed, 1857 deselected in 93 s |

The one failure was `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, which fails now and then for a reason outside this work; its pending fix was not applied. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branches below gained docs commits after that check, so these commits were rebased onto `efa69caf`. Between `1dac3f62` and the rebased tip, `7891e9f4`, only `docs/state.md`, `docs/log/README.md` and the entries of three branches below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `7891e9f4`, `lint` (458 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass. The state page's date, brought up to date on a branch below, is why `docs` passes now.

**The stack, simulated with `git merge-tree` on both trunks** at `7891e9f4`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the ten earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 13a37bb1)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as a0fc1a6e), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `7891e9f4` adds only this entry and the log index's row. `tools/docs_check.py --base efa69caf` and `tools/repo_check.py --commits efa69caf..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 419 changed lines before this entry, without `uv.lock` (412 added, 7 removed: code 133, tests 232, docs 54), against the build plan's estimate of about 550, which counts the entry.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: followed, unchanged, still **proposed**.
- **The owner's answer 5 of 2026-12-27** carried out here: an Admin or a Pack Approver may activate and retire packs, as `may_activate` says.
- No ledger type or ref is added: reads write no entry.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/api.md`, `docs/architecture/packs.md`, `core/packs/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing in the web app calls these routes yet.** That is the web branch `wp/WP-UI-13-packs-on-server`.
- **The routes are tested on SQLite only.** No test runs them on PostgreSQL.
- **Not verified:** an id holding a NUL byte (`GET /api/packs/%00`) would likely answer 500 on PostgreSQL, which refuses NUL in text, where SQLite answers 404. Only a signed-in, approved account can send it. Nothing was changed for it.
- **Run on Windows only.**
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; upgrading an active pack waits for Phase 3; and a pack id is not tied to its author until WP-PK-03.
