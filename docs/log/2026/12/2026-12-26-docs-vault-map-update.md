---
title: "docs: the knowledge base and its map brought up to date"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: docs/vault-map-update
pr: null
work_package: null
author: Yash3510
areas: [docs]
tags: [4ce, log, documentation]
---

# docs: the knowledge base and its map brought up to date

## What changed

- **One tree holds all the pushed lines of work.** The branch starts at the web app's line (`wp/WP-UI-06-session-end`, `08c5bfae`: the accounts port, the account screens and the Knowledge screens), then merges the model gateway (`wp/WP-MD-01-embeddings`, `0518f2a6`, branches 1 to 15) and the map of the knowledge base (`docs/vault-map`, `39e872f6`). No branch pushed before it held both the web app's line and the gateway.
- **The map holds every page.** The `fource-models` package has its card. The two decision records written for this work, ADR-0045 and ADR-0048, are named on the map's page and on a card under the canvas's live decision index, which lists every record. The security policy, which only the map's page linked, has a card too. Two canvas groups grew downwards to take the new cards; no card or group moved, and none was dropped.
- **The work log's index lists three entries it had left out:** WP-F-10, WP-F-11 and the gitleaks exception (ADR-0047).
- **The state page** covers the fifteen gateway branches where it described the first, the accounts work's fourteenth branch and the Knowledge screens, records the batch of 2026-12-10 to 2026-12-18 as merged, and no longer gives ADR-0035 and ADR-0036 as blocking a landing that has happened.
- **The overview and the layout page** name the screens and routes the server now has, the session and sign-out routes among them, and Pack Studio as built on stand-in data. **The API page** says the model server's settings are checked at start-up.
- **The frontend page** no longer says the web UI isn't built, that its types are generated, or that TypeScript modules are camelCase; it names all eight roles, the sign-up switch and the ended-session browser tests, ticks Node 24 in CI, and links the web app's README. It no longer speaks of `apps/web` landing on `4ce-core` as ahead, marks the folders of its layout tree that are only planned, and gives the generated types to the rest of WP-UI-05.
- **The index** lists the web data contract, the decision index carries the merge's date, and the project README no longer calls the server and the web app not built.

## Why

The owner asked on 2026-12-26 for the docs to be brought up to date. The map was drawn on the trunk, before the accounts, account screens, Knowledge and model gateway work, so the vault showed none of it, and each line had written its own part of the summary pages without seeing the others'.

## How the lines were merged

Each as its own merge commit, so both histories stay as they were pushed. No code file conflicted.

- **The gateway** (`bc76a130`): the two indexes conflicted. The decision index takes the gateway's row for ADR-0045 and the web line's row for ADR-0046, which carries the later amendment. The work log takes every row, newest first.
- **The map** (`1ceb23bc`): the work log's index conflicted. It takes every row, the map's among those of 2026-12-24, and the later `updated` date.

## Files

| Path | Change |
| --- | --- |
| `docs/map/README.md`, `knowledge-base.canvas` | the new package and records, the security policy's card |
| `docs/state.md` | the gateway, the accounts work's fourteenth branch, Knowledge, the merged batch, next up |
| `docs/architecture/overview.md`, `repository.md`, `api.md` | what the server and the web app have |
| `docs/architecture/frontend.md` | claims the code no longer bears out; the README link |
| `docs/README.md`, `docs/adr/README.md`, `README.md` | the missing row, the date, the project layout |
| `docs/log/README.md` | the three missing rows and this entry's |

## How it was verified

On Windows 11. At `979142cc`, this entry's first commit, which changes only docs:

- `uv run python tools/docs_check.py --base 1ceb23bc`, the merge that holds all three lines: passed.
- `uv run python tools/docs_check.py --base bc76a130`, the branch's first merge commit, fails on one rule: it finds two work-log entries, this one and the one the merged map branch brings.
- `uv run python tools/repo_check.py` and `uv run python tools/repo_check.py --commits 08c5bfae..HEAD`: both exit 0.

At `8240f7b6`, the commit before this entry:

- `just test`: 1332 passed, 112 deselected (the PostgreSQL, Redis and MinIO tests) in 235 s.
- The web app's lint and unit tests, step by step, with ESLint on all cores: ESLint, Prettier and the design lint clean; svelte-check 1592 files, 0 errors, 0 warnings; Vitest 122 files, 827 tests passed; the web tools' tests 3 files, 21 passed.
- A script for this check, not kept in the repository. It takes as pages every tracked Markdown file that `.obsidian/app.json` shows, and requires each link and file card of the map to resolve (headings included), canvas ids to be unique, no card to overlap another, each card to lie inside one group of its colour, every page to be named on the map's page and canvas or listed by an index named there (a package README may also be reached through the overview's subsystems table), and every node, line and link of the map at `39e872f6` to be still there. Its output at `979142cc`:

```
map page: 186 of 186 pages: 26 named, 11 via the overview's subsystems, 22 via docs/adr/README.md, 12 via docs/architecture/README.md, 105 via docs/log/README.md, 1 via docs/research/README.md, 9 via docs/templates/README.md
canvas: 186 of 186 pages: 49 named, 22 via docs/adr/README.md, 105 via docs/log/README.md, 1 via docs/research/README.md, 9 via docs/templates/README.md
group g-why grew from 384 to 480; same place and width
group g-rules grew from 326 to 396; same place and width
pages 186; canvas: 9 groups, 43 cards, 3 lines; added ['code-10', 'rules-06', 'why-00']
no problems
```

### After the review before pushing

The review's fixes are the commits after `56b09c5f`. At `ca139750`, the last of them:

- Every recipe of `just check`, one by one: `lint` (369 files already formatted, ruff clean, pyright 0 errors), `imports` (16 contracts kept, 0 broken), `repo-check`, `neutrality`, `docs`, `licences` (80 components) and `secrets` passed; `test`: 1332 passed, 112 deselected; `web-e2e`: 119 passed. `web-lint` and `web-test` step by step, with ESLint on all cores: ESLint, Prettier, the design lint and svelte-check (1592 files, 0 errors, 0 warnings) clean; Vitest 827 passed; the web tools' tests 21 passed.
- The PostgreSQL tests (`pytest -m postgres`, PostgreSQL 18.6, a selector event loop): the first run had 58 passed and 1 failed, `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, with `assert ['done', 'queued'] == ['done']`; a second run had 59 passed. It is the timing race of that test which `fix/WP-F-07-recurring-occurrence-race` records, not in this tree; `core/jobs` and the test's body are as on `4ce-core` at `3536a078`.
- The canvas, in Obsidian 1.15.1 on a copy of the vault at 1026×802: 52 nodes and 3 lines load, and the three new cards draw inside their groups. It showed the "How we work" group's title running over the border of the grown "Why" group; `ca139750` fixes that. Afterwards the title is clear of it in the dark theme at zoom 0.45 and the light theme at zoom 0.34.
- The map script, again: 186 of 186 pages on both, no problems; the "Why" group is now 450 high, where the output above says 480.

## Decisions

- No new ADR.
- Decision records and work-log entries stay on the map through their indexes, as before, apart from the two named records.
- Not decided yet, and the owner's to decide: the docs check counted from the first merge commit (`bc76a130`) fails its one-entry rule, because the map branch merged after it brings its own entry. It passes counted from `1ceb23bc`, which holds all three merged lines. Either that is this branch's base, or `docs/vault-map` lands on `4ce-core` first, or the two entries are accepted once, as PR #5's were.

## Docs updated

The pages under [Files](#files).

## Known limits and follow-ups

No issues are open for these.

- [Frontend](../../../architecture/frontend.md), [design system](../../../architecture/design-system.md), [web screens](../../../architecture/web-screens.md) and the [web data contract](../../../architecture/web-data-contract.md) are still marked `planned`, though much of what they describe is built. Changing that is their owner's call.
- `.env.example` and ADR-0045 name `docs/architecture/models.md`, which isn't written yet.
- History has no milestone pages yet (`last_processed_commit` is null).
- `wp/WP-SK-05-skills-data` and `fix/WP-F-07-recurring-occurrence-race` are pushed and not in this tree, so neither are their pages.
