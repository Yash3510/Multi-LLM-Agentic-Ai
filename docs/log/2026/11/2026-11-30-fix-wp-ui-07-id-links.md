---
title: "apps/web: in-app links keep an id as it is"
type: log
status: implemented
owner: R3
updated: 2026-11-30
date: 2026-11-30
branch: fix/WP-UI-07-id-links
pr: null
work_package: WP-UI-07
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: in-app links keep an id as it is

## What changed

- **`appHref`** ([the fix](../../../architecture/frontend.md#fix-ids-in-in-app-links)) puts only the base path in front of a path, as `resolve('/')` gives it, instead of reading the path as a route id.
- **Every link built from an id encodes it** with `encodeURIComponent`: the run view's four links and its Audit button, the audit sheet's two, the assessment's two, the status line's and the sidebar's.

## Why

Found in the review of draft PR 14, and approved by the owner as its own fix after Correct (2026-11-30). SvelteKit's `resolve()` reads its argument as a route id, so `Link` dropped a segment shaped like a route group (an id `(draft)` sent the link to `/evidence`) and threw on one holding `[y]` while the page rendered. No link encoded its id either, so a `?`, `#` or `%` in one broke it.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/ui/app-href.ts`, `app-href.test.ts` | only the base path in front |
| `apps/web/src/lib/ui/components/StatusLine.svelte`, `status-line.test.ts`, `AppShell.svelte` | the run link and the sidebar's chat links encode their ids |
| `apps/web/src/routes/runs/[runId]/` (`+page.svelte`, `audit/+page.svelte`, `assessment/+page.svelte`, `assessment/assessment.test.ts`) | the run view's, the audit sheet's and the assessment's links encode their ids |
| `docs/architecture/frontend.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-08-assessment-verdicts` at `2154d95`). Tests first, each failing before the fix:

- `app-href.test.ts`, `(draft)` and `x[y]z` kept: failed (`/evidence/(draft)` became `/evidence`; `x[y]z` threw), then 2 passed.
- `status-line.test.ts`, a run id `run 1?#` encoded: failed, then 7 passed.
- `assessment.test.ts`, a run id `run [y]?` and an evidence id `(draft) #1` encoded: failed (the page threw), then 4 passed.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), all exit 0, on `0e7238a`:

- `lint`: 240 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-08-assessment-verdicts`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1484 files, 0 errors, 0 warnings. `web-test`: 97 files, 612 tests; tools 16 tests. `web-e2e`: 42 passed, every link in them through the new `appHref`.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The fix sits in `appHref`, which every `Link` uses, rather than in each link: the route-id reading was the cause. The encoding has to be at each link, where it is known which part of the path is an id.
- In the run view, the links to evidence check the source's evidence id in the loop, so its type narrows for `encodeURIComponent`.

## Known limits and follow-ups

- The replica's links built with `resolve('/x/[id]', …)` (chats, notes, automations, channels, the workspace) keep `(x)` and `[x]` but don't encode `?`, `#` or `%`.
