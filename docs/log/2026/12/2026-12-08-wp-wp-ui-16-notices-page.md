---
title: "apps/web: the notices page"
type: log
status: implemented
owner: R3
updated: 2026-12-08
date: 2026-12-08
branch: wp/WP-UI-16-notices-page
pr: null
work_package: WP-UI-16
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the notices page

## What changed

- **`/admin/notices`** ([WP-UI-16, part 2](../../../architecture/frontend.md#wp-ui-16-part-2-the-notices-page)): every bundled component the build lists, as a compact table.
  - The columns are the component, its version, its licence (a service's reads "In its notice"), how it's used ("Imported", or "Separate service, unmodified") and its source, as a link that leaves 4CE.
  - Each row opens to its licence and notice text in Plex Mono, and a service's row to its image.
  - The page draws at once: skeleton rows while the list loads, then the source's refusal if it doesn't load or is malformed.
- **A Notices link in the admin strip.** The admin area's guard is unchanged: admins only, while web-screens.md's open question on who may read the notices is unsettled.
- **The table fits the admin frame from a tablet up.** Cells wrap at spaces, hyphens and the slashes in a name or address, never inside a word, and a name or licence stays whole between them. On a phone the table scrolls sideways within its frame.
- **Part 1's full check** is recorded here.

## Why

Step 14 of the build order, web-screens.md's `/admin/notices`: "list every bundled component with its version, licence and where to get its source, as §2.7 requires". The owner chose on 2026-12-08 to build the list from the app's own build files; part 1 built the list. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/admin/notices/` (`+page.ts`, `+page.svelte`, `notices.test.ts`) | the page and its tests |
| `apps/web/src/routes/admin/+layout.svelte`, `e2e/notices.spec.ts` | the admin strip's link and the browser test |
| `docs/architecture/frontend.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on part 1, `wp/WP-UI-16-notices` at `bb99b4e`). Tests first, each failing before its change:

- `notices.test.ts`: a package's and a service's columns with the source as a link, a row opening to its text and a service's to its image, and skeleton rows while the list loads, then the refusal. Failed (no page), then 3 passed.
- `e2e/notices.spec.ts`, on desktop and tablet: failed on both, waiting 30 s for the admin strip's Notices link; with the link, 2 passed.
- The table's width, measured on the demo build's dev server (port 4314). Its 21 entries hold the longest name, version, licence and address among the build's 77.
  - At 1440 px the table was 1,442 px wide in a 1,168 px frame. It now fits, with 13 of the 21 rows on one 32 px line and none over two.
  - At 768 px, the tablet size, it was 708 px wide in a 694 px frame, with the source column 61 px wide and a row 269 px tall, as addresses broke every few letters. It now fits, with the tallest row 109 px.
  - At 375 px the page was 606 px wide: the table's 22 screen-reader labels escaped its scroll frame. It's now 375 px, with the table scrolling within its 343 px frame.
  - The text reads as before, spaces included. A unit test caught a two-word name read as "Objectstore" when its space sat inside a piece; spaces now sit between pieces.
- In the browser, the strip's Notices link is marked as the current page on its page, with no console errors.
- `npm test`: 118 files, 724 tests. svelte-check 1575 files, 0 errors, 0 warnings. ESLint and Prettier clean on the changed files; design lint clean.

**Part 1's tip, `bb99b4e`:** every `just check` recipe run directly (`just` isn't installed here), in a separate checkout set up as a fresh clone is:

- `lint`: 265 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs` (base `origin/4ce-core`): exit 0. `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1569 files, 0 errors, 0 warnings. `web-test`: 117 files, 721 tests; tools 21 tests. `web-e2e`: 98 passed.

**This branch's tip, `446b7f2`:** every `just check` recipe, run the same way. No branch follows this one yet, so the results are recorded here, in a docs-only commit after it:

- `lint`: 266 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs` (base `origin/wp/WP-UI-16-notices`, part 1): exit 0. `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1575 files, 0 errors, 0 warnings. `web-test`: 118 files, 724 tests; tools 21 tests. `web-e2e`: 100 passed.

**Not run:** `just secrets` (gitleaks isn't installed here; the trunk's CI finding is in [part 1's entry](2026-12-08-wp-wp-ui-16-notices.md#the-trunks-ci)); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The admin area's guard is unchanged: admins only, until web-screens.md's open question on who may read the notices is settled.
- A compact table (28 px rows), as the design system gives a long list.
- The load hands the page the list's promise, so the page draws at once with skeleton rows, and the refusal is the source's own message.
- The loading state is announced by hidden text in a busy region, as a label on a plain `div` isn't read out.
- Cells break at spaces, hyphens and after slashes, never inside a word. The app's `word-break: break-word` stays as it is elsewhere; these cells set it back to normal, as it let the table squeeze a column to a few letters.
  - A name or licence stays whole between its pieces ("lang-python", "Apache-2.0").
  - An address or version may also break after a hyphen, as MinIO's release tag, 28 characters long, needs to fit a tablet.
- The source's link text drops `https://`; the link goes to the full address and says it leaves 4CE.

## Known limits and follow-ups

- Admins only, until the open question is settled.
- The Python packages' notices aren't listed; the server's own will cover them.
- The dev server's list holds the app's direct dependencies only; the build lists every copy it ships.
- On a phone (375 px) the table scrolls sideways within its frame, and the admin strip, now five items, scrolls 6 px within itself, as it's built to.
