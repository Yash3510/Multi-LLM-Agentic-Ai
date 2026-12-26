---
title: "apps/web: installed skills on the fake"
type: log
status: implemented
owner: R3
updated: 2026-12-19
date: 2026-12-19
branch: wp/WP-SK-05-skills-data
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: installed skills on the fake

## What changed

- **The data the Skills pages read** ([WP-SK-05, part 1](../../../architecture/frontend.md#wp-sk-05-part-1-installed-skills-on-the-fake)): `listInstalledSkills`, `getInstalledSkill`, `approveSkill`, `disableSkill` and `uninstallSkill`, with their types, on the fake.
- **Four stand-ins:** two built-in skills, a third-party draft that runs a script and reaches the network, and one the organisation added, now disabled. Their hashes are worked out from their files.
- **Approvals:** approving needs Skill Approver. A skill that needs a tier-3 pack, runs scripts or reaches the network needs two approvers; the second must be someone else and covers what the first did. A disabled skill starts its approvals again.
- **The ledger:** `skill.approve`, `skill.disable` and `skill.uninstall`, in the skills group, as proposed names.
- **R1's question 8 is recorded as decided** in web-screens.md: WP-SK-05 is split, and Skill Studio is a Phase 3 package, planned.

## Why

Step 14 of the build order, skills. The owner approved the plan on 2026-12-18 ("Yes to all"): (a) split WP-SK-05, building `/admin/skills` and `/admin/skills/[skillId]` now, with Skill Studio and its related work a Phase 3 package, planned, whose id R1 assigns; (d) the ledger names `skill.install`, `skill.approve`, `skill.disable` and `skill.uninstall`, marked proposed. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/types.ts` | the skill types and five calls |
| `apps/web/src/lib/data/fake.ts` | the stand-ins, approvals, disabling and uninstalling; `skill.*` entries in the skills group |
| `apps/web/src/lib/data/fake.test.ts` | six tests |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on WP-UI-09, part 5 at `f04505c6`. Tests first, with the tests at `a24de593` and part 5's code:

- `npx vitest run src/lib/data/fake.test.ts`: the six new tests failed, each with a TypeError (the calls didn't exist yet). With the code, the file: 102 passed. With the rule that a second approval covers what the first did taken out for a moment, the six: 1 failed, 5 passed; put back, all pass. The whole suite: 118 files, 748 tests passed.
- `npm run check`: svelte-check 1577 files, 0 errors, 0 warnings. ESLint and Prettier clean on the changed files.
- `uv run python tools/neutrality_check.py`: first exit 1, on a sector word in a built-in skill's stand-in text in `fake.ts`; reworded at `63d88cac`, then exit 0. A scan for key-like values in the changed files: nothing found.

**WP-UI-09, part 5's tip, `f04505c6`:** every recipe `just check` runs, run directly in a separate worktree: 17 of 18 exit 0. pytest 808 passed, 97 deselected; svelte-check 1577 files, 0 errors, 0 warnings; Vitest 118 files, 742 tests passed; the web tools' tests 3 files, 21 passed. The browser tests: 110 passed and 1 failed, `icons.spec.ts` on `/ui` (desktop) timing out after 30 s while it waited for the network to go quiet, the intermittent failure [the sovereignty entry](2026-12-01-wp-wp-ui-04-sovereignty-live.md) looked into. Its trace shows every request done within about 1 s of the load and none left open; a type check in another worktree was running at the same moment. Run again alone on the same commit: 111 passed (2.0m). gitleaks wasn't run (not installed).

The full `just check` of this branch's tip is recorded in the entry for WP-SK-05, part 2.

## Decisions

- **New names, not the workspace's:** `InstalledSkill` and `listInstalledSkills`, so this lands beside the workspace's `Skill` and `listSkills` until a later part removes those.
- **Built-in skills first, then the rest newest first,** so a new install shows at the top of what the organisation added.
- **A second approval covers what the first did,** so two people approve the same thing; choosing other groups means starting again.
- **The installer may approve a skill that needs one approver:** web-screens.md asks for a second person only where a skill needs a tier-3 pack, scripts or network access.
- **Built-in and pack skills can be disabled but not uninstalled:** they come with 4CE or with their pack.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-1-installed-skills-on-the-fake) (part 1), the [web data contract](../../../architecture/web-data-contract.md#skills) (Skills), [web screens](../../../architecture/web-screens.md) (question 8 decided; Skill Studio planned as a Phase 3 package) and the [work log](../../README.md).

## Known limits and follow-ups

- The skill format is a stand-in until WP-SK-01 and WP-SK-02 settle it.
- One version per skill: upgrades and their permission diffs are the Phase 3 package's.
- The fake checks only the Skill Approver role; the real backend must enforce every rule itself.
- `icons.spec.ts` still waits for `/ui`'s network to go quiet and timed out once more in part 5's check; waiting for the page itself is a separate change, as [the stand-in gaps entry](2026-12-11-fix-wp-ui-10-stand-in-gaps.md) noted.
