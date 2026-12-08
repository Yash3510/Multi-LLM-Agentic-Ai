---
title: "apps/web: the pitch demo's six steps"
type: log
status: implemented
owner: R3
updated: 2026-12-07
date: 2026-12-07
branch: wp/ADR-0035-pitch-demo
pr: null
work_package: "ADR-0035 §13 (no WP id in §12)"
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the pitch demo's six steps

## What changed

- **The pitch demo's browser test** ([the pitch demo, part 1](../../../architecture/frontend.md#the-pitch-demo-part-1-steps-2-to-6-against-the-fake)) gains steps 2 to 6, so all six run against the demo build:
  - 2: evidence read into boxes, the assessment's verdicts with their clauses and a calculation, and a run the Challenger sends back once over a rounded ratio, replanned, then approved at the gate;
  - 3: the second sector pack activated and made the working pack, the shell taking its word, and the run's starter told that a second person must approve;
  - 4: an authority rule routing an approval to the Approver;
  - 5: the stored run's release verified, unchanged, and its evidence pack exported from the receipt;
  - 6: Pack Author given, a limit changed in Pack Studio with its tests passing, and the new version signed into the ledger.
- No screen changes.

## Why

Step 15 of the build order ("the full pitch demo as a browser test, first against the fake API"), as ADR-0035 §13 asks: "The pitch demo script is a browser test". Step 14 waits: classification and skills were deferred by the owner, and the notices page needs a decision on where its list comes from. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/e2e/pitch-demo.spec.ts` | steps 2 to 6 |
| `docs/architecture/frontend.md`, `web-screens.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `wp/WP-UI-14-approve` at `a000955`):

- `e2e/pitch-demo.spec.ts`: step 6 failed on the verification page's tip (`3e0e4ad`, before Pack Studio: no Pack Studio link); here, all six steps passed on desktop and tablet, 12 in 1.2 minutes.
- No app code changed, so the unit tests, svelte-check and the lints aren't affected; ESLint is clean on the spec.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- Each step is its own test, so one failing step doesn't hide the others, and each starts from the demo's own data.
- Steps whose data must carry over move through the shell, not by loading an address, as a reload resets the demo's data.
- The test shows where the demo meets the fake today rather than hiding it: in step 3 the run's starter is refused, as a second person can't sign in within the demo's page; in step 5 the verification page opens from its address, as the QR codes wait for the owner.

## Known limits and follow-ups

- The Playwright snapshots in light, dark, reduced motion, Hindi and print (ADR-0035 §13) need baselines for each platform CI runs on (Linux, Windows, macOS); how they're made needs a decision.
- Running the demo against the real server (step 15's second half) waits for the server's screens.
- A second person approving within the demo needs a way to switch people without losing the page's data.
