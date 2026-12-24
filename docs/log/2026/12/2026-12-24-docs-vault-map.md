---
title: "docs: the map of the knowledge base and the vault's look"
type: log
status: implemented
owner: R1
updated: 2026-12-24
date: 2026-12-24
branch: docs/vault-map
pr: null
work_package: null
author: Yash3510
areas: [docs]
tags: [4ce, log, documentation]
---

# docs: the map of the knowledge base and the vault's look

## What changed

- **A map of the knowledge base,** [`docs/map/README.md`](../../../map/README.md), first in the index's "Start here" and in its pages table. It names seven areas (Start, Now and next, How it works, The code, Why, What changed, How we work), says which question each answers and where to start, draws how they link in a diagram coloured by area, and explains how to read Obsidian's graph and colour it to match: eight colour groups, the filters, and the display and force settings.
- **The same map as a canvas,** `docs/map/knowledge-base.canvas`: one coloured group of cards per area, each card opening its page. The state page and the work-log and decision-record indexes show live, from their first heading, so their properties don't fill the card. Three lines (records, decide, describe) join groups on sides that carry no title, so no line crosses one. Canvas is switched on in `core-plugins.json`.
- **`app.json`** shows each package's `README.md` (eight under `core/`, two under `apps/`) while the rest of the source trees stay hidden, hides the generated `build/` folder, and turns off Obsidian's inline title.
- **`SECURITY.md`** is linked from the map's "How we work" row. Nothing linked to it before, so the graph, which hides pages without links, never showed it.
- **Documentation rules:** the vault section describes these settings and says the graph's look is per person; the layout table gains `map/`.

## Why

The owner asked for a knowledge base anyone can understand at a glance, above all in Obsidian's graph, without deleting, renaming or moving any page. The graph drew every page in the same grey, so its structure didn't read. Colour groups, filters and forces are per-person settings: `graph.json` isn't shared, and the repo check allows only `app.json`, `core-plugins.json` and `templates.json` under `.obsidian/`. So the map page carries the settings, and its diagram and canvas use the same colours. Showing the package READMEs ties the code to the architecture pages that link to them. Hiding the inline title stops every folder index opening with "README" above its own heading.

## Files

| Path | Change |
| --- | --- |
| `docs/map/README.md` | new: the map page, which also links `SECURITY.md` |
| `docs/map/knowledge-base.canvas` | new: the map as an Obsidian canvas |
| `docs/README.md` | the map first in "Start here" and in the pages table |
| `docs/architecture/documentation.md` | the vault's shared settings, the per-person look, and `map/` in the layout table |
| `.obsidian/app.json` | package READMEs shown, `build/` hidden, inline title off |
| `.obsidian/core-plugins.json` | Canvas on |
| `docs/log/README.md` | this entry's row |

## How it was verified

- `uv run python tools/docs_check.py --base origin/4ce-core` (origin/4ce-core at `3536a078`): passed, with no problems reported.
- The pre-commit and commit-message hooks on every commit (gitleaks, the repo, neutrality and docs checks, the Conventional Commit and word checks): passed.
- The rest of `just check`, recipe by recipe, on `13bfdf9f` with this entry in the working tree: `just lint` (ruff format: 279 files already formatted; ruff check: all checks passed; pyright: 0 errors, 0 warnings), `just imports` (14 contracts kept, 0 broken), `just repo-check` and `just neutrality` (exit 0), `just secrets` (gitleaks over the branch's history: passed) and `just test` (808 passed, 97 deselected: the PostgreSQL, Redis and MinIO tests) in 180 s.
- Not run: `just licences` (no dependency changed), and `just web-lint`, `just web-test` and `just web-e2e` (nothing under `apps/web` changed).
- In Obsidian 1.15.1 on Windows 11, `app.metadataCache.isUserIgnored` with the new filters: `core/identity/README.md`, `apps/web/README.md`, `apps/server/README.md`, `docs/adr/README.md` and the root `README.md` are shown; `core/identity/src/fource_identity/__init__.py`, `apps/web/src/lib/README.md`, a `README.md` under `apps/web/node_modules/` and `build/sbom/python.cdx.json` are hidden. Exactly the ten package READMEs under `core/` and `apps/` are shown.
- The graph with the map's settings: 130 pages in seven colour clusters, `SECURITY.md` among them, checked on screen in the dark and light themes at 1536×912.
- The canvas, in Obsidian at 1536×912 (zoom 0.55, dark theme) and 1048×820 (zoom 0.34, light theme): 49 nodes and 3 lines load, the three live cards find their headings, and no line, line label or live card's title touches a group's title, measured from the rendered elements' boxes. Closing and reopening it in Obsidian leaves the file unchanged (`git status` clean).

## Decisions

- Graph colours, forces, CSS snippets and community plugins stay per person, as [ADR-0031](../../../adr/0031-documentation-knowledge-base.md) and the repo check have it; the map page documents the settings instead. Sharing `graph.json` would need the repo check's allow-list and `.gitignore` widened, which is left to a human.
- The canvas is kept as Obsidian writes it, one node per line and no final newline, so opening it in Obsidian doesn't change the file.
- No page was deleted, renamed or moved.

## Docs updated

`docs/map/README.md` (new), `docs/README.md`, `docs/architecture/documentation.md` and `docs/log/README.md`.

## Known limits and follow-ups

- GitHub shows the canvas as JSON; the map page's table carries the same links. No issue: nothing to fix.
- Each person sets the graph's colours once, from the map page. Sharing them needs the repo check changed (no issue yet: the owner's call).
- The live cards point at their pages' first headings (`#State`, `#Work log`, `#Architecture decision records`). Renaming one blanks its card until the canvas is updated, and the docs check doesn't read canvases (no issue yet).
