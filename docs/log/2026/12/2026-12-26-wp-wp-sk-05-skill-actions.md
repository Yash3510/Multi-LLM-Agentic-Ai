---
title: "apps/web: approving, disabling and uninstalling a skill"
type: log
status: implemented
owner: R3
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-SK-05-skill-actions
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: approving, disabling and uninstalling a skill

## What changed

- **Approve, Disable and Uninstall on a skill's page** ([WP-SK-05, part 6](../../../architecture/frontend.md#wp-sk-05-part-6-approving-disabling-and-uninstalling-a-skill)). Approving is for the whole organisation or chosen groups, by two people where the skill runs scripts, reaches the network or needs a tier-3 pack. Each action names its ledger entry, or says why it was refused.
- **The right to approve comes with the skill opened** (`SkillDetail.mayApprove`), and `listInstalledSkills` gives the skills alone.

## Why

§7.27, steps 6 and 7, and web-screens.md, `/admin/skills`: the owner approved approving, disabling and uninstalling on 2026-12-18 ("Yes to all"). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/admin/skills/[skillId]/` (`+page.svelte`, `ApproveDialog.svelte`, `actions.test.ts`) | the actions, their questions and their tests |
| `apps/web/src/routes/admin/skills/` (`+page.svelte`, `skills.test.ts`) | the list without the right to approve |
| `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`) | `mayApprove` moves from the list to the skill |
| `apps/web/e2e/skills.spec.ts` | the browser test |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 5 at `76d96884`. Tests first, with the tests at `4f0f6258`:

- `npx vitest run src/routes/admin/skills src/lib/data/fake.test.ts` with part 5's code: 10 failed, 111 passed. With the code: 5 files, 121 tests passed.
- `npx playwright test e2e/skills.spec.ts`: 8 passed (desktop and tablet). The new test failed twice first: once on its own wrong text, and once on a fault it found, one question serving two actions, whose button turned from Disable to Uninstall as it closed. Each action now has its own question.
- svelte-check: 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files; the repo and neutrality checks exit 0 at each commit.
- The dialog, a first approval and the uninstall question were looked at on the demo data at 1280 px: nothing overflows and the console is quiet.

The full `just check` of this branch's tip is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **On the skill's page, not in the list:** the approved plan put the actions on `/admin/skills`. Here nobody approves a skill without its flags and its text a glance away. web-screens.md says so now.
- **Nobody is chosen beforehand,** so a skill is never approved for more people than meant. A second approver's choice comes filled in, since it must cover what the first did.
- **Skill Approver alone approves,** as the data already had it (part 1). §7.27 also names an Admin; open question 13 in web-screens.md asks the owner.
- **The same person may press Approve twice and is refused, with the reason,** rather than the page guessing who they are from a name.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-6-approving-disabling-and-uninstalling-a-skill) (part 6), the [web data contract](../../../architecture/web-data-contract.md#skills), [web screens](../../../architecture/web-screens.md) (both Skills screens, and open question 13) and the [work log](../../README.md).

## Known limits and follow-ups

- The browser offers the actions; it doesn't enforce them. The real backend must check the role, the second approver and what each approval covers.
- An Admin without Skill Approver may disable and uninstall, but not approve, until open question 13 is settled.
