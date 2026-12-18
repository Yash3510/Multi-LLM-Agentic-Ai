---
title: "apps/web: the stand-in data's assessments and higher role"
type: log
status: implemented
owner: R3
updated: 2026-12-11
date: 2026-12-11
branch: fix/WP-UI-10-stand-in-gaps
pr: null
work_package: WP-UI-10
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the stand-in data's assessments and higher role

## What changed

- **Every run has an assessment** once its Analyst is done ([the fix](../../../architecture/frontend.md#fix-the-stand-in-datas-assessments-and-higher-role)): the stored run's verdicts and calculations, under the pack the run was asked under (name, version and hash), with its gate's authority result when it has one. A run whose Analyst failed has none.
- **The higher role names a pack role an Admin holds:** under an authority result the gate's role is Admin, the core role the stand-in packs give their Approver. The queue's "Who decides" reads Admin and the run is an Admin's to decide; the fake refuses anyone else the release, saying "This needs a higher role: Approver."; withholding and returning stay open to anyone.
- **The sign-off panel** names the higher role with the core role behind it, "This needs a higher role: Approver (Admin).", and leaves Approve to the data source's check, as it can't see the person's roles. Under maker-checker the run's starter is still told someone else must approve.
- **The docs:** the frontend page's fix, the data contract's `listApprovals`, `getAssessment` and `decide`, web screens' assessment, sign-off and approvals, and the design system's gate line.

## Why

The follow-ups' fix of 2026-12-09 left two gaps in the fake's data: a live run's assessment said no rules applied, and nobody could release a run an authority rule routed to a higher role. The owner asked for both on 2026-12-10 and chose how the higher role works: "The higher role names one of the pack's roles, whose core role says who may approve; the stand-in packs give it Admin. Demo data only; record the real rule-pack schema question as open for R1." The owner asked for no pull requests (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/fake.ts`, `fake.test.ts` | every run's assessment; the gate's role under an authority result, the queue's gate role and who it's for, and the refusal |
| `apps/web/src/lib/ui/components/SignOffPanel.svelte`, `signoff.test.ts` | the authority line with its core role; Approve left to the data source |
| `apps/web/e2e/pitch-demo.spec.ts`, `approvals.spec.ts` | steps 3 and 4, and the batch size run in the queue |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch, stacked on `wp/WP-UI-11-verify-signed-out` at `b277cf6e`. Tests first, each failing before its change:

- The assessments (`be3f3c10`): `fake.test.ts`, every run's assessment under its own pack and the authority result on it, failed (2). The pitch demo's step 3, the Batch checks run's assessment, failed: no paragraph with "Rules from". Then `npx vitest run src/lib/data/ src/routes/runs`: 135 passed; `npm run e2e -- e2e/pitch-demo.spec.ts e2e/assessment.spec.ts --project=desktop --project=tablet`: 16 passed.
- The higher role (`46a51278`): `fake.test.ts`, the batch size question's gate going to Admin, an Admin's to decide and release, failed (`expected { role: 'reviewer', …(4) } to match object { role: 'admin', … }`); someone without Admin refused, who may still withhold, passed before and after, as it guards the refusal. `signoff.test.ts`, the authority line with its core role and Approve open, and the starter's line under maker-checker too, failed (2). On the desktop project, `approvals.spec.ts`'s batch size run and the pitch demo's step 4 failed against `be3f3c10`: no "This needs a higher role: Approver (Admin)." Then `npx vitest run src/lib/data/ src/lib/ui/components/ src/routes/approvals src/routes/runs`: 452 passed; `npm run e2e -- e2e/pitch-demo.spec.ts e2e/approvals.spec.ts e2e/assessment.spec.ts --project=desktop --project=tablet`: 22 passed.
- ESLint and Prettier clean on the changed files.

`just check`, each recipe run directly on `d972ef0f`, the commit that adds this entry, as `just` isn't installed here, with the Mac kept awake (`caffeinate -i`; the power log shows no sleep during the run): 17 of 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks (the docs check against `b277cf6e`), the SBOM, the licence gate, the import scan and the bundle check; pytest 808 passed (97 deselected); the web lint and the design lint; svelte-check 1576 files, 0 errors, 0 warnings; Vitest 737 passed, and the tools' 21. The browser tests: 100 passed and 1 failed, `icons.spec.ts` on `/ui` timing out after 30 s while it waited for the network to go quiet, the intermittent failure [the sovereignty entry](2026-12-01-wp-wp-ui-04-sovereignty-live.md) looked into. Its trace, kept this time, shows the page loaded in about 1 s and all 109 of its requests done within 2 s, with none left open in the trace and no frame drawn after the load, so what held the network open is still not known. Run again on the same commit, the browser tests: 101 passed (desktop, tablet and the server project).

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The owner's choice for the higher role, as demo data: the fake sets the gate's role to Admin for the stored authority result, whose role is Approver; the data contract doesn't list a pack's own roles yet.
- The panel doesn't learn the person's access roles, which would need a new call on the run and chat pages; the queue already says whose it is, and the refusal says why.
- Under maker-checker the starter's line comes before the authority line, as it says why their Approve is disabled.
- A live run's assessment repeats the stored run's verdicts, as every run reads the stored run's evidence.

## Docs updated

`docs/architecture/frontend.md` (the fix, and the follow-ups' fix's "Not changed"), `web-data-contract.md` (`listApprovals`, `getAssessment`, `decide`), `web-screens.md` (the assessment, sign-off and approvals), `design-system.md` (the sign-off panel's gate line) and `docs/log/README.md`.

## Known limits and follow-ups

- Open for R1: whether a rule pack's `approver_role` (free text in the fixture, such as "Department Head") names one of the pack's roles, by id or label, and so which core role decides.
- The demo's person, Asha Rao, holds Admin and Core has no maker-checker, so she may release the batch size run she asked; whether the starter of a run routed to a higher role may approve it is the owner's to decide.
- Someone without the higher role sees Approve open in the panel, and learns it isn't theirs when the release is refused.
- At a Reviewer's gate the fake checks no role, as before.
- `icons.spec.ts` waits for `/ui`'s network to go quiet, which Playwright advises against and which failed once here for a reason not yet known; waiting for the page itself instead is a separate change.
