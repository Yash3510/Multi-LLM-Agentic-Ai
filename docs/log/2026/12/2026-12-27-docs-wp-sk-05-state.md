---
title: "docs: the state after knowledge and skills"
type: log
status: implemented
owner: R3
updated: 2026-12-27
date: 2026-12-27
branch: docs/WP-SK-05-state
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [docs]
tags: [4ce, log, state, frontend]
---

# docs: the state after knowledge and skills

## What changed

- **`docs/state.md`'s screens paragraph** records the batch of 2026-12-18 as merged (six merges ending at `3536a078`) and CI green there on Linux, Windows and macOS (run 50306259253).
- **A paragraph of its own for Knowledge (WP-UI-09) and Skills (WP-SK-05),** on fourteen branches for the owner to merge, and how they join the project lead's branch that reads collections from the server.
- **The owner's decisions of 2026-12-18** on both, and two questions the skills screens leave open: who may approve a skill, and images from other hosts in an answer's markdown.

## Why

The state was last updated on 2026-12-18, and the docs check refuses one older than a week. Each branch of the stack recorded its own part; the state, which covers all of them, is refreshed once on top and merged last, so the trunk never ends a merge with it out of date.

## Files

| Path | Change |
| --- | --- |
| `docs/state.md` | the screens paragraphs, the owner's decisions and two open questions |
| `docs/log/README.md` | this entry's row |

## How it was verified

On macOS (arm64), Node 24.21.0. `just` isn't installed here, so each recipe of `just check` was run directly, in a worktree of its own, on the tip of each branch whose entry points here:

| Branch | Tip | svelte-check | Unit tests | Browser tests |
| --- | --- | --- | --- | --- |
| `wp/WP-SK-05-skills-page` (part 3) | `2e85675e` | 1587 files | 121 files, 760 tests | 113 |
| `wp/WP-SK-05-approver-way-in` (part 4) | `571ba5f3` | 1588 files | 122 files, 762 tests | 115 |
| `wp/WP-SK-05-skill-page` (part 5) | `76d96884` | 1591 files | 123 files, 779 tests | 117 |
| `wp/WP-SK-05-skill-actions` (part 6) | `6f9c93e7` | 1593 files | 124 files, 785 tests | 119 |
| `wp/WP-SK-05-install-data` (part 7) | `8450992d` | 1599 files | 127 files, 841 tests | 119 |
| `wp/WP-SK-05-install` (part 8) | `3a8bc2e4` | 1601 files | 128 files, 846 tests | 121 |
| `wp/WP-SK-05-remove-workspace-skills` (part 9) | `87e58e20` | 1596 files | 127 files, 838 tests | 125 |
| `docs/WP-SK-05-state` (this one) | `239086a1` | 1596 files | 127 files, 838 tests | 125 |

- **On every one of them** nothing failed in any test: svelte-check found 0 errors and 0 warnings, pytest passed 808 (97 deselected: the PostgreSQL, Redis and MinIO tests, which have CI jobs of their own), and the web tools' 21 tests passed.
- **17 of the 18 recipes exit 0 on parts 3 to 9.** The docs check fails there on `docs/state.md`'s age alone, which this branch puts right: at `239086a1` all 18 exit 0. Only this entry changed after that.
- **gitleaks wasn't run** (not installed), so `just secrets` first runs in CI.
- **CI hasn't run on these branches:** it runs on pull requests and on `4ce-core`, and the owner asked for no pull requests (2026-11-30). Linux and Windows first see this work when it's merged.
- **The merge:** each branch merged in order onto `3536a078` with `git merge-tree --write-tree` and `git commit-tree`, touching no branch: all clean, and each result is its branch's own tree. So one merge of this branch gives the same tree.

**With the project lead's work:** `wp/WP-UI-09-collections-on-server` (`8f70aaa4`) and part 8's code (`18563b6a`) merged in a trial that wasn't kept. Three docs pages conflicted (`frontend.md`, `web-data-contract.md` and the log's index), each settled by keeping both sides. All 18 recipes exit 0 on the result: pytest 1,420 passed, 125 deselected; svelte-check 1,625 files, 0 errors, 0 warnings; 138 files, 970 unit tests; 131 browser tests, some of them against a real `fource-server`.

Tried by hand on that trial merge, with a real server and a new database:

- An Admin opens everything, someone with no role waits for approval, and an author is kept out of the admin pages.
- **A Skill Approver on the server isn't one to the app yet:** `/admin/skills` sends them home, because the guard asks the fake for the person's roles (`myAccessRoles()`), though the server's session already carries them.
- **People's Overview shows the stand-in people** while Access roles beside it lists the server's, because `listUsers()` is still the fake's.

## Decisions

- **One entry for every full check,** so a branch low in the stack isn't changed, and all above it rebuilt, to record its own.
- **The trial merge isn't pushed.** Joining the two stacks is a change of its own, for the owner to approve.

## Docs updated

`docs/state.md` and `docs/log/README.md`.

## Known limits and follow-ups

- Part 9 changes the model editor's create page, as `wp/WP-UI-09-collections-on-server` does, so joining the two takes a hand edit there, and one of its tests still counts the workspace's skills.
- Reading a person's own roles, and People's list, from the server: proposed to the owner, not started.
- `docs/state.md` is 75 lines; shortening its older sections is left for the weekly planning.
