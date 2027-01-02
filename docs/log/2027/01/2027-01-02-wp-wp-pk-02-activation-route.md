---
title: "Pack system: turning a pack on or off through the API"
type: log
status: implemented
owner: R1
updated: 2027-01-02
date: 2027-01-02
branch: wp/WP-PK-02-activation-route
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [apps/server, core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: turning a pack on or off through the API

## What changed

An Admin or a Pack Approver can now turn an installed pack on or off through the API. On the server as shipped, retiring works and activating is refused: nothing can check a signature before WP-PK-03.

- **`PATCH /api/packs/{id}`** sends `{"active", "version"}` with the CSRF header and answers `{"pack", "ledger"}`: the pack as the list now shows it, and the number of the `pack.activate` or `pack.retire` entry, or `null` when the pack already was as asked. `version` picks which installed version to activate, the newest when absent, and is not read when retiring.
- **Every refusal writes nothing** and carries a whole sentence to show as it is: 403, the two 404s, the eight 409s of activating and retiring, and 422 for a bad body.
- **`create_app(packs=)`** takes what activation is checked with. Without it the app passes `PackChecks()`, which refuses every activation.
- **The registry reads past a damaged `version` column.** A row whose column isn't a version now counts as the pack's oldest, where it failed every read of the registry.

The API page says the whole rule, under [turning a pack on or off](../../../architecture/api.md#turning-a-pack-on-or-off).

## Why

WP-PK-02, the pack loader, fifteenth branch, stacked on [`wp/WP-PK-02-any-role`](2027-01-02-wp-wp-pk-02-any-role.md) (`44262082`).

It is the route of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`, its section 18): decision D14's one activation route, which calls D12's `activate_pack` or `retire_pack`, with D7's refusing verifier unless another is passed. It carries out the owner's answers 2 to 5 of 2026-12-27.

Where the build differs from the plan, or goes beyond it:

- **`registry.py` changed too** (`07c5ed33`, test first). The server may update the `version` column. With a value that is no version there, the route would have answered 500 after a retirement it had already committed, and `GET /api/packs` failed for the whole organisation.
- **The pack in the answer is read in a second session,** after the change has committed, so that a failure to show it never undoes the change.
- **`MAY_ACTIVATE` is written once:** the routes use `core/packs`' own, and the copy in the server's pack routes is gone.
- **The test of `pack_altered` changes a `pack_versions` column,** because a migrated database refuses updates to `pack_files`.
- **The tests went in as three commits** before the route, not one. Two are over the size guide: `f02051dd` (110 changed lines) and `62de6d63` (162).

## Files

| Path | Change |
| --- | --- |
| `apps/server/src/fource/server/routes/packs.py` | the `PATCH` route, its guard, what it takes and answers |
| `apps/server/src/fource/server/deps.py` | `pack_checks_of` |
| `apps/server/src/fource/server/main.py` | `create_app(packs=)`; the pack routes' module is imported as `pack_routes` |
| `core/packs/src/fource/packs/registry.py` | where a row with a damaged `version` column sorts |
| `apps/server/tests/test_packs.py` | the route's tests |
| `core/packs/tests/test_registry.py` | one new test, for the damaged column |
| `core/packs/README.md` | the order of `installed_versions` |
| `docs/architecture/api.md` | the route, its guard and every code |
| `docs/architecture/packs.md` | what calls activation, and the order of the reads |
| `docs/state.md` | what an Admin or a Pack Approver can now do |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, as run while building:

| Test commits | Before the code | With it |
| --- | --- | --- |
| `f02051dd` (activating and retiring) | 7 failed with 405 and the 11 older tests passed, run with the fixture not yet passing `packs=` | passing with `3352c54c` |
| `62de6d63` (each refusal) | 24 errors, the whole file: `create_app` had no `packs` argument | passing with `3352c54c` |
| `4c413198`, `2bf06d75` (a damaged `version` column) | each failed with `ValueError`, "'tampered' is not a version" (registry file: 1 failed, 17 passed) | `test_packs.py` 25 passed, `test_registry.py` 18 passed (`07c5ed33`) |

`19561f1e` tightens the guard and altered-row tests; no separate count was recorded for it.

Broken on purpose, each caught by `test_packs.py`, then restored:

| What was broken | What failed |
| --- | --- |
| the route's guard changed to any approved account | the test of who may turn a pack on or off (1 failed, 23 passed) |
| the body's `version` ignored | the test of each refusal's sentence (1 failed, 23 passed) |

The route's guard and the service refuse the same people with the same 403, so the one assertion that tells them apart is a Viewer sending an empty body.

A review before pushing read all 442 changed lines as they then stood and found one thing of weight and two small ones. The API page and a test comment said the 403 comes before the body is looked at, but a body sent as JSON that doesn't parse is 422 for any caller: both reworded (`479c6e35`). The new order of `installed_versions` was not said in the README or the docstring: added (`9a522512`). The third is the size of `62de6d63`, named above; no commit was rewritten for it.

**The full check and the PostgreSQL tests** first ran on `9929afa8f02f709376f475713f9d708dde591809`, this branch's code before it was moved (below), on Windows 11. The recipes of `just check`, one at a time:

- `lint`: 459 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 228 files scanned, 6 bundled services checked. No dependency is added or changed.
- `test`: 1856 passed, 127 deselected in 1243 s.
- `web-e2e`: 101 passed, **not on its first run.** Three runs of the unchanged recipe stopped before any test (`Timed out waiting 60000ms from config.webServer`; the demo build alone took 68 s, and the laptop was on battery at the first). One run with the same commit's demo build already served, which the config reuses, gave 93 passed and 8 failed, each a desktop test of the first batch that ran out of its 30 s. With that server stopped, the unchanged recipe on mains power passed all 101. This branch changes nothing in `apps/web/`.
- `web-lint` and `web-test` were not run, for the same reason.

The PostgreSQL tests, against a local server, passed on their first run: 65 passed, 1918 deselected in 131 s. None of them calls the route, activating or retiring, so they show that nothing else broke, not that the route works on PostgreSQL. The Redis and MinIO tests were not run: this branch changes no Redis or file-store code.

**Moved, and run again.** The branches below gained their work-log entries after that check, so these commits were rebased onto `44262082`. Between `9929afa8` and the rebased tip, `9a522512`, only `docs/state.md`, `docs/log/README.md` and the entries of seven branches below differ, so `test`, `licences`, `web-e2e` and the PostgreSQL tests were not repeated. At `9a522512`, `lint` (466 files already formatted, pyright 0 errors), `imports` (17 kept, 0 broken), `repo-check`, `neutrality`, `docs` and `secrets` all pass.

**The stack, simulated with `git merge-tree` on both trunks** at `9a522512`, by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, the fourteen earlier pack branches and this one:

| Trunk | Last line |
| --- | --- |
| The trunk the stack was built on, `3536a078` | `the whole stack lands in order (as 11b412c0)` |
| The trunk as it is now, `origin/4ce-core` at `29f60bcd` | `the whole stack lands in order (as d3d56a0f), with docs/log/README.md and docs/state.md merged line by line` |

Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `9a522512` adds only this entry and the log index's row. `tools/docs_check.py --base 44262082` and `tools/repo_check.py --commits 44262082..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 449 changed lines before this entry, without `uv.lock` (414 added, 35 removed: code 98, tests 306, docs 45), against the build plan's estimate of about 550, which counts the entry.

## Decisions

- [ADR-0019](../../../adr/0019-pack-spec-namespacing-and-versioning.md), the pack spec: followed, unchanged, still **proposed**.
- **The owner's answers 2 to 5 of 2026-12-27:** activation refuses every pack until signatures can be checked; content whose tests nothing can run cannot activate; one version is active at a time and upgrades wait for Phase 3; an Admin or a Pack Approver may activate and retire.
- **No ledger type is added:** the route writes `pack.activate` and `pack.retire`, which the owner approved on 2026-12-27 (answer 1).
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`docs/architecture/api.md`, `docs/architecture/packs.md`, `core/packs/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **No pack activates on a real server** before signatures can be checked (WP-PK-03), and none with tested content before its runner: rules (WP-RL-01), calculators (WP-CA-01), documents (WP-RD-01), workflows (WP-RT-03). Test results are not stored.
- **No upgrades until Phase 3:** another version is refused until the active one is retired.
- **A pack id is not tied to its author** until WP-PK-03, so another author's higher version of the same id installs, and activates once the first is retired.
- **The route has not been run on PostgreSQL,** and neither have activating and retiring.
- **Not verified, from reading only:** a damaged `manifest` column can still fail the registry's reads, and so the route's answer after a change it has committed; and a `signatures` column edited to something that is not a mapping would likely crash activation instead of refusing it.
- **Web:** `wp/WP-UI-13-activation-on-server` is to connect the switch to this route, and `wp/WP-UI-13-working-pack-on-server` the pack switcher to the active packs.
- **Run on Windows only.**
