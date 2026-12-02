---
title: "apps/web: sovereignty kept live, on receipts, and the pitch demo's first step"
type: log
status: implemented
owner: R3
updated: 2026-12-02
date: 2026-12-01
branch: wp/WP-UI-04-sovereignty-live
pr: null
work_package: WP-UI-04
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: sovereignty kept live, on receipts, and the pitch demo's first step

## What changed

- **A live sovereignty store** ([WP-UI-04, part 2](../../../architecture/frontend.md#wp-ui-04-part-2-sovereignty-kept-live-on-receipts-and-the-pitch-demos-first-step)) asks the data source every 3 seconds while anything watches it, and stops when nothing does.
- **Paused while the tab is hidden** (2026-12-02, after the full check's review): the store stops asking while the tab is hidden and asks at once when it shows again.
- **The egress pill shows the live count** in every top bar, through a wrapper (`LiveEgress`): the pill stays presentational, as its caller polls. A monitor that isn't running shows as not observed, never zero.
- **The Sovereignty page stays current:** it starts from what it loaded and takes each newer answer.
- **The compact sovereignty view on receipts:** the external-calls line has the `sovereignty` glyph and opens the Sovereignty page, keeping its words.
- **The pitch demo script is a browser test** (`e2e/pitch-demo.spec.ts`, ADR-0035 §13), with its first step: from the shell to the Sovereignty page, nothing leaving.
- **Step 7's check results** are recorded in its work-log entry, run in a separate checkout set up as a fresh clone is.

## Why

Step 8 of the build order (web-screens.md, `/sovereignty`: "live: the count updating as samples arrive"; the receipt's compact view; "the pitch demo test starts here with step 1"). The last part of step 8. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/ui/sovereignty.svelte.ts`, `sovereignty.test.ts` | the live store |
| `apps/web/src/lib/ui/components/LiveEgress.svelte`, `live-egress.test.ts`, and the eight pages with a top bar | the live egress pill |
| `apps/web/src/routes/sovereignty/` (`+page.svelte`, `sovereignty.test.ts`), `e2e/sovereignty.spec.ts` | the page kept live |
| `apps/web/src/lib/ui/components/ReceiptStrip.svelte`, `signoff.test.ts` | the compact view on receipts |
| `apps/web/e2e/pitch-demo.spec.ts` | the pitch demo, step 1 |
| `docs/architecture/frontend.md`, `web-screens.md`, `design-system.md`, `docs/state.md`, `docs/log/README.md`, `docs/log/2026/12/2026-12-01-wp-wp-ui-01-case-tabs.md` | the docs, and step 7's check results |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-04-sovereignty` at `b4f68a6`). Tests first, each failing before its change:

- `sovereignty.test.ts` (the store), asking on a 3-second beat while watched and stopping when not: failed (no store), then passed.
- `live-egress.test.ts`, the pill with the live count: failed (no wrapper), then passed. Two of the page's tests then failed: the store's answer from an earlier test hid the page's loaded facts. The page now takes only answers newer than its opening; a test that it follows a newer count passes, with the page's 4.
- `signoff.test.ts`, the receipt's count opening the Sovereignty page: failed, then 12 passed. The UI's and routes' unit tests together: 94 files, 525 passed.
- `e2e/pitch-demo.spec.ts`, step 1: failed against the home page before this change (no pill), then with the sovereignty, cases, run view and sign-off tests 22 passed on desktop and tablet.

**Every check,** each `just check` recipe run directly (`just` isn't installed here), on `8e2c505`, in a separate checkout set up as a fresh clone is:

- `lint`: 246 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0, and with `--base wp/WP-UI-04-sovereignty`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1506 files, 0 errors, 0 warnings. `web-test`: 102 files, 632 tests; tools 16 tests.
- `web-e2e`: the first run had 53 passed and one timeout, `icons.spec.ts` waiting 30 s for `/ui`'s network to go quiet while the machine was busy with other work. Run again alone on the same commit: 54 passed.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

**After the review of the full check** (2026-12-02). The full check on `8e2c505` passed every recipe except one browser test: `icons.spec.ts` timed out after 30 s on `/ui`, waiting for the network to go quiet. Looked into:

- **Not polling.** Nothing on `/ui` watches the sovereignty store (it has no `LiveEgress`), and the store asks only while something watches; the fake source makes no requests anyway. On the demo build, three times out of three, `/ui` made 98 requests at load (67 scripts, 27 stylesheets, 2 images, a font and the page), each done within about 35 ms. The network was quiet after about 0.75 s, with no request in the next 8 s and none left pending.
- **Not two runs sharing ports.** The only browser test run then was the check's own; the next one started after it ended.
- **Not load alone.** The `/ui` test run 180 times (30 repeats on desktop and tablet, three rounds) while typed ESLint ran in the other checkout, as it did then: all passed. So did the later full runs (54 alone on `8e2c505`, 58 on `cbf5adc`).
- **Not known.** The failing run left no trace (the config keeps none, and the next run cleared its results), so what held `/ui`'s network open for 30 s isn't known. The test's wait stays as it is: nothing on `/ui` polls, so the review's condition for changing it doesn't hold. The check script now keeps a trace of any failing browser test.

The store now pauses while the tab is hidden, as the review asked in any case. `sovereignty.test.ts`, pausing while hidden and asking at once when shown, and not asking when watching starts in a hidden tab: failed (it asked 6 times while hidden), then 3 passed; with the pill's and the page's tests 8 passed; svelte-check 1506 files, 0 errors, 0 warnings.

**Every check again** on `c702dce`, with the pause: each `just check` recipe run directly, all exit 0, in the separate checkout:

- `lint`: 246 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs`: exit 0 with `--base origin/wp/WP-UI-04-sovereignty`; `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1506 files, 0 errors, 0 warnings. `web-test`: 102 files, 634 tests; tools 16 tests. `web-e2e`: 54 passed, `icons.spec.ts` on `/ui` among them.

## Decisions

- A wrapper feeds the pill rather than the pill polling: the pill's own comment and test have its caller poll, and one store serves the pill and the page.
- The page ignores an answer already in the store when it opens: it may be older than the page's own load.
- The store pauses while the tab is hidden: against the real server, every hidden tab would otherwise keep asking every 3 seconds. A tab shown again asks at once, so its count isn't stale.
- The sovereignty browser test matches the shell's destination exactly, as the pill's name now contains "Sovereignty" too.

## Known limits and follow-ups

- Admin can't re-run the canary or the audit yet: that needs the server's actions and the person's role in the session. It is in the plan; it waits for those.
- No loading state yet (skeleton values before the first sample).
- The pitch demo test has step 1; steps 2 to 6 join as their screens are built.
- What held `/ui`'s network open for 30 s, once, on `8e2c505` isn't known; a recurrence now leaves a trace.
- The chat's typing indicator (`ChannelView`, from the earlier shell work) also asks every 3 seconds in a hidden tab; it is outside this work.
