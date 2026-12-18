---
title: "docs: the state after the screens batch"
type: log
status: implemented
owner: R3
updated: 2026-12-18
date: 2026-12-18
branch: docs/state-after-the-screens-batch
pr: null
work_package: null
author: Pranay Munj
areas: [docs]
tags: [4ce, log, state, frontend]
---

# docs: the state after the screens batch

## What changed

- **`docs/state.md`'s screens paragraph** says what's on `4ce-core` (through `d32219fb`, the five merges of 2026-12-10), what CI found there, and the batch on branches for the owner to merge: the verification page signed out, the stand-in data's fix, the sign-in focus fix, the QR codes, the pitch demo's snapshots, and this refresh, merged last.
- **CI on `d32219fb` as it was** (run 48563295330): Linux and Windows passed; macOS failed one browser test, Pack Studio's on the tablet, which `fix/WP-UI-06-sign-in-focus` fixes. That fix and its CI run are in this batch.
- **The screens' decisions** gain the owner's of 2026-12-09 to 2026-12-18, and R1's two questions from the stand-in data's fix are open questions.

## Why

The state was last updated on 2026-12-10, and the docs check refuses one older than a week. Each branch of the batch recorded its own part; the state, which covers all of them, is refreshed once on top, and merged last, so the trunk never ends a merge with it out of date.

## Files

| Path | Change |
| --- | --- |
| `docs/state.md` | the screens paragraph, the screens' decisions and an open question |
| `docs/log/README.md` | this entry's row |

## How it was verified

- `uv run python tools/docs_check.py --base bbf6ed6c` (the branch below): passed.

## Decisions

- A branch of its own for the state, stacked on the batch, and the last step of its merge command (the owner, 2026-12-18).
- The CI run on `d32219fb` is recorded as it was, with the failed macOS test named.

## Docs updated

`docs/state.md` and `docs/log/README.md`.

## Known limits and follow-ups

- The batch's draft pull request carries six work-log entries, one for each branch, so its pull-request rules job, which asks for exactly one, is expected to fail; each branch has its one entry against its own base.
- The licence gate reads only the Python SBOM, so npm packages are checked by hand; this branch adds none.
- `docs/state.md` is 71 lines; shortening its older sections is left for the weekly planning.
