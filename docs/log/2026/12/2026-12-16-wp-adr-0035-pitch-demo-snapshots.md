---
title: "apps/web: the pitch demo's snapshots, through Git LFS"
type: log
status: implemented
owner: R3
updated: 2026-12-18
date: 2026-12-16
branch: wp/ADR-0035-pitch-demo-snapshots
pr: null
work_package: "ADR-0035 §13 (no WP id in §12)"
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the pitch demo's snapshots, through Git LFS

## What changed

- **A snapshot set of its own,** `npm run e2e:snapshots` ([the pitch demo, part 3](../../../architecture/frontend.md#the-pitch-demo-part-3-the-snapshots)): the pitch demo's screens, one for each step, and the audit sheet, each in light, dark, reduced motion, Hindi and print, 35 images in all, compared on every run.
- **The images are macOS's,** stored through Git LFS, which `.gitattributes` already asked of every PNG; they are the repository's first LFS files.
- **The audit sheet is paper in either theme,** on screen and in print, which the images found. In the dark theme its parts drew with the dark colours: faint stage names, review text and chips, an empty table row, and a logo, sign-off step and glyph gone white on white, on screen and when printed from the dark theme. On screen the sheet now takes paper's colour roles, as print gives the whole page, with the light theme's prose ink, which `theme.css` now names once (`--prose-light`) for the light theme and the sheet; and `Logomark`, `StageRail` and `NodeGlyph` take `paper`, which keeps their light look.
- **The docs:** the frontend page's part 3, the screen spec's pitch demo, the design system's tokens, print rules and checks, the repository page's Git LFS notes and the web README.

## Why

ADR-0035 §13 asks for Playwright snapshots of the pitch-demo screens in light, dark, reduced motion, Hindi and print; they waited for a decision on how they're made (the owner, 2026-12-08). The owner chose on 2026-12-10 a separate set, `npm run e2e:snapshots`, with macOS's images, kept out of `just check`, and on 2026-12-15 to commit the images through Git LFS, installed for this repository only.

## Files

| Path | Change |
| --- | --- |
| `apps/web/playwright.snapshots.config.ts` | new: the set's own config, a demo build on port 4313 |
| `apps/web/snapshots/pitch-demo.spec.ts` | new: the screens and the modes |
| `apps/web/snapshots/images/` | new: 35 PNG images, through Git LFS |
| `apps/web/package.json` | the `e2e:snapshots` script |
| `apps/web/src/routes/runs/[runId]/audit/+page.svelte` | the sheet takes paper's colour roles; its logo and rail are on paper |
| `apps/web/src/lib/ui/components/Logomark.svelte`, `StageRail.svelte`, `NodeGlyph.svelte` | `paper`: the light look in either theme and in print |
| `apps/web/src/lib/ui/tokens/theme.css` | the light theme's prose ink named once (`--prose-light`), for its prose role and the sheet |
| `apps/web/svelte.config.js` | type checking covers the new files |
| `apps/web/README.md`, `docs/architecture/frontend.md`, `web-screens.md`, `design-system.md`, `repository.md`, `docs/log/README.md` | the docs |

## How it was verified

In `apps/web` unless named otherwise, on macOS.

- `npm run e2e:snapshots`: the first run wrote the 35 images; two more runs, before and after the move to `snapshots/images/`, passed 35 of 35 (1.4 m).
- Every image was looked at: the right screen and step in each mode, with no loading or error state. Only the dark theme's audit sheet was wrong (What changed).
- With the fix (`139654f4`): `npx vitest run` on the six test files of the sheet, its components and the tokens (both `audit.test.ts`, `node-glyph.test.ts`, `rail.test.ts`, `shell.test.ts`, `contrast.test.ts`): 6 files, 35 tests passed. `npx svelte-check --tsconfig ./tsconfig.json`: 1,581 files, 0 errors, 0 warnings. `npx prettier --check` and `npx eslint` on the changed files, and `node tools/design-lint/check.mjs` from the root: clean.
- `npm run e2e:snapshots` with the fix and the old images: 4 failed, the on-screen audit images (light, reduced motion and Hindi with 1,715 pixels past the threshold, dark with 10,325); 31 passed, the printed audit sheet among them.
- `npm run e2e:snapshots -- --update-snapshots=all`, then each new image compared with the old one, pixel by pixel (Pillow): 30 byte-identical; the four on-screen audit images changed (9,643 pixels in light, reduced motion and Hindi, 20,121 in dark); and Packs in Hindi differed in 19 pixels by 1/255 in one channel, the text smoothing of the header's external-connections badge, which the fix doesn't touch, so its old image was kept. The four new audit images were looked at. `npm run e2e:snapshots` on the final 35: 35 passed (1.4 m).
- The sheet before the fix (a demo build of `9f6ff57f`) and after it, photographed at the set's fixed moment in each theme, on screen and in print, by a throwaway Playwright script (not committed): light print is byte-identical before and after (0 of 620,114 pixels differ); after the fix dark print is identical to light print, pixel for pixel; and on screen the two themes differ only in the sheet's 1 px frame (3,830 pixels, its whole edge), which keeps the page's line colour.
- Git LFS, before the push: the 35 images staged and nothing else; `git check-attr filter` gives `lfs` for all 35; `git lfs ls-files` lists 35; the index holds pointers (26 of 130 bytes, 9 of 131); `uv run python tools/repo_check.py`: exit 0; a scan for generic keys over the 35 pointer texts found nothing (gitleaks isn't installed here, so it wasn't run). The push uploaded 29 LFS objects, as six screens' reduced-motion images are byte-identical to their light ones; `git lfs push --dry-run origin wp/ADR-0035-pitch-demo-snapshots` then lists nothing.
- The full check ran on the top of the batch, `docs/state-after-the-screens-batch`, whose log has its results.

## Decisions

- One screen for each step, as the demo shows it: the Sovereignty page (step 1); the stored run's assessment (step 2); Packs (step 3); the review before release that asks for a higher role, after step 4's question in a conversation (Approvals was the first choice, but its queue is empty until a run waits there); the verification page (step 5); Pack Studio (step 6), reached as step 6 reaches it, after the demo's person becomes a Pack Author; and the audit sheet, which prints the record with its QR code.
- The desktop width only, 1440 px: the tablet width would double the images, and ADR-0035 §13 names the modes, not the widths. The app scrolls inside its own frame, so a full-page picture stops at the window's height; the window grows instead until nothing in it scrolls, and each image holds the whole screen.
- A fixed moment (2026-12-10, 10:00), time zone (Asia/Kolkata) and browser locale (`en-IN`), so times and ages draw the same on every machine; CSS animations and the caret are stopped, Playwright's defaults.
- The images sit in `snapshots/images/`, set by the config's `snapshotPathTemplate`: Playwright's own folder, `pitch-demo.spec.ts-snapshots`, isn't kebab-case, and the repo check refused it.
- A port of its own (4313) and no reuse of a running server, so no image comes from another checkout's build.
- Git LFS is git-lfs 3.8.1 (MIT; Homebrew's build, no runtime dependencies), set up for this clone only with `git lfs install --local`. It added four hooks to the clone's `.git/hooks` (`post-checkout`, `post-commit`, `post-merge`, `pre-push`), where there were only samples, so nothing was overwritten, and its filter settings to the clone's own config; no global setting changed.
- The owner chose to fix the dark audit sheet in this batch, before the images' first push (2026-12-16), and then the whole fix (2026-12-18): paper's colour roles alone can't reach the logo or the stage rail, whose dark looks come from their own `[data-theme='dark']` rules, which also applied in print.
- Paper keeps the light theme's prose ink, as print does. `theme.css` names it once, `--prose-light`, beside the roles, and both the light theme's `--color-prose` and the sheet point at it, so the two can't drift apart. It isn't a primitive: the primitives are the hex ramp `contrast.test.ts` pins.
- The preview's frame keeps the page's own line colour; only the sheet inside it is paper.
- Comparisons stay at Playwright's defaults: a pixel may differ by its colour threshold (0.2), and no pixel may differ beyond it.

## Docs updated

`docs/architecture/frontend.md` (the pitch demo, part 3), `web-screens.md` (the pitch demo), `design-system.md` (Tokens, Print and Checks), `repository.md` (Git LFS), `apps/web/README.md` and `docs/log/README.md`.

## Known limits and follow-ups

- Linux's and Windows's images wait for a CI job a person adds; its checkout must turn on `lfs: true`, or it compares against LFS pointer files. CI's current checkouts don't fetch LFS files, and `just check` doesn't run the set.
- A clone needs Git LFS to get the images; without it the set fails on every image.
- `/ui`'s snapshots (ADR-0035 §13), every component in every state, are a follow-up of their own.
- The tablet width has no images.
- Dark-theme regressions on the audit sheet are caught only by the snapshot set, which isn't in `just check` yet.
- Printing from the dark theme has no image of its own: the print mode is the light theme's. It was compared with light print once, outside the set (How it was verified).
- Only the audit sheet is paper: other screens printed from the dark theme keep their parts' dark look, as the design system's print rules are for records.
- The Packs table is wider than the window at 1440 px, and Core's Deactivate button is cut off; the images show it as it is (a follow-up).
- GitHub keeps every LFS file pushed, against the repository owner's storage, so a new image is committed only when a screen's look is meant to change. `--update-snapshots` alone rewrites only the images that fail; `--update-snapshots=all` also rewrites those that differ only in text smoothing (seen once: 19 pixels, by 1/255).
- The licence gate reads only the Python SBOM, so npm packages are checked by hand; this branch adds none.
