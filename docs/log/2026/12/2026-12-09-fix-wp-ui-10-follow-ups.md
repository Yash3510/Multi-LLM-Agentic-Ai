---
title: "apps/web: each run's own pack, and Pack Studio's second person"
type: log
status: implemented
owner: R3
updated: 2026-12-10
date: 2026-12-09
branch: fix/WP-UI-10-follow-ups
pr: null
work_package: WP-UI-10
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: each run's own pack, and Pack Studio's second person

## What changed

- **A run's receipt names the pack it was asked under** ([the fix](../../../architecture/frontend.md#fix-each-runs-own-pack-and-pack-studios-second-person)). The fake keeps the whole working pack on a run when its question is asked, and the run closes with that pack's name, version and hash in its receipt. So the details panel's Receipt tab and the evidence pack's rule pack name it too. Before, every scripted run closed with the stored run's receipt: Core 1.0.0.
- **The gate role reads in the words of the run's own pack.** A run's pack (`RunPack`) carries the pack's names for the roles it renames, on the queue's `Approval` and the sign-off request's `Gate`. "Who decides" in the approval queue and "Who approves" in the sign-off panel name the role in those words, whichever pack is working: a run asked under Batch checks reads Release reviewer after Core is working again. With no run's pack, a role is named in the working pack's words, as before.
- **Pack Studio's browser test goes on to a second person's approval:** after its author is refused, the 4CE Administrator is made a Pack Approver, signs in and approves Core 1.1.0, and the approval's ledger entry shows.
- **The pitch demo's step 3** checks that the released run's Receipt tab names Batch checks 0.3.0.
- **The docs:** the design system's sign-off panel and approval queue now name the gate role in the words of the pack the run was asked under, not the working pack's; the data contract says the receipt's pack, and the pack on an `Approval` and a `Gate`, are the one the run was asked under.

## Why

The approval queue's fix left three follow-ups ([its entry](2026-12-09-fix-wp-ui-10-approval-queue-pack.md), known limits; and the demo's second person, out of scope): the receipt still named Core 1.0.0, "Who decides" named the gate role in the working pack's words, and Pack Studio's browser test stopped at its author's refusal. The owner asked for all three on 2026-12-09 ("Yes, all three"), with the design system's line changed to the run's own pack's words. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/fake.ts`, `types.ts` | a run keeps the pack it was asked under; its receipt names it; the queue's approvals and the gate carry it, with its role names (`RunPack`) |
| `apps/web/src/lib/ui/components/AccessList.svelte`, `SignOffPanel.svelte`, `apps/web/src/routes/approvals/+page.svelte` | `roleName` takes a run's pack; the sign-off panel and the queue pass it |
| `apps/web/src/lib/data/fake.test.ts`, `apps/web/src/lib/ui/components/signoff.test.ts`, `apps/web/src/routes/approvals/approvals.test.ts` | the unit tests |
| `apps/web/e2e/pitch-demo.spec.ts`, `apps/web/e2e/studio.spec.ts` | step 3's Receipt tab; Pack Studio's second person |
| `docs/architecture/frontend.md`, `design-system.md`, `web-screens.md`, `web-data-contract.md`, `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `fix/WP-UI-10-approval-queue-pack` at `5919e276`). Tests first, each failing before its change:

- **The receipt** (`6e8551df`): `fake.test.ts`, a run asked under Batch checks and withheld with Core working, its receipt and its evidence pack's rule pack naming Batch checks 0.3.0 and its hash: failed against `5919e276` (the receipt named Core 1.0.0), then `npx vitest run src/lib/data/`: 126 passed. `e2e/pitch-demo.spec.ts`, step 3's released run's Receipt tab reading Batch checks 0.3.0: failed against `5919e276` (the tab read Pack Core 1.0.0 and its hash), then passed on desktop and tablet.
- **The gate role** (`bd066dfd`), four tests: in `fake.test.ts`, the queue's Batch checks run carrying its pack's role names, and the maker-checker gate carrying the run's pack; in `approvals.test.ts`, a Batch checks run's "Who decides" reading Release reviewer with no working pack, and a Core run's reading Reviewer with Batch checks working (it replaces the test of the working pack's words, which the owner's decision reverses); in `signoff.test.ts`, "Who approves: Release reviewer, not Asha Rao, who started it" for a Batch checks run. All four failed against `6e8551df`: the pack had no role names, the gate had no pack, the queue's row read Reviewer, and the panel read "Who approves: Reviewer, not Asha Rao, who started it". Then `npx vitest run src/lib/data/ src/routes/approvals/ src/lib/ui/components/signoff.test.ts`: 148 passed; svelte-check 1575 files, 0 errors, 0 warnings.
- **Pack Studio's browser test** (`b95f4ce6`) changed only the test, so it had nothing to fail on first: `npm run e2e -- e2e/studio.spec.ts --project=desktop --project=tablet`: 8 passed. ESLint and Prettier clean on the changed files.
- In the browser, on the demo build's dev server at 1440 × 900: with Batch checks activated and made the working pack, the question asked in CASE-0143's chat reached the gate, and its starter was told someone else must approve it. With Core made the working pack again, the queue read Batch checks@0.3.0 and Release reviewer. Signed in as the 4CE Administrator, the run's sign-off page read "Who approves: Release reviewer, not Asha Rao, who started it". The console showed `InvalidStateError: Transition was aborted because of invalid state. Document hidden` on navigations, from the page's view transitions while the browser pane counted the page as hidden; this change touches no navigation code.

`just check`, each recipe run directly on `c358e556`, as `just` isn't installed here, with the Mac kept awake (`caffeinate -i`; the power log shows no sleep during the run): all 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `5919e276`), the SBOM, the licence gate, the import scan and the bundle check; pytest 807 passed (97 deselected); the web lint and the design lint; svelte-check 1575 files, 0 errors, 0 warnings; Vitest 732 passed, and the tools' 21; Playwright 100 passed on desktop and tablet. The commits after it change only the docs; the docs, repo and neutrality checks pass on the last.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The run keeps the whole pack it was asked under, so its receipt takes the pack's hash and its gate takes the pack's role names from the same place. The server will know a run's pack from the run's own record.
- The role names travel with the run's pack as data, so the queue and the sign-off panel look up no installed pack, and a pack switched or deactivated later doesn't change them.
- The sign-off panel follows the queue: both name the same gate role, so both use the run's own pack's words. The owner's request named "Who decides"; the panel's "Who approves" is the same role, changed with it.
- `roleName` keeps the working pack's words for what isn't a run's: the access roles list and its dialog, Pack Studio's note on the roles it needs, and the empty queue's roles checked.
- The approval queue's fix entry says the receipt's pack shows in Sign-off details; it shows in the details panel's Receipt tab, which step 3 now checks.
- Pack Studio's browser test signs in as the 4CE Administrator the way the pitch demo's step 3 does, with the demo's own people.
- The data contract's `updated` date stays 2026-12-08, the date the gitleaks branch (`fix/ADR-0047-gitleaks-exception`) also gives it. A later date there conflicts with that branch when the two land with nothing between them; with it, every landing order of the open branches merges cleanly (checked with `git merge-tree`).

## Known limits and follow-ups

- The stored chats' runs, and their assessments, were asked under Core and still name it.
- The fake routes every gate to the reviewer role, so a pack's names for other roles don't show in the queue or the panel. An authority rule's higher role is the name the rule gives it, not an access role, so it isn't renamed.
