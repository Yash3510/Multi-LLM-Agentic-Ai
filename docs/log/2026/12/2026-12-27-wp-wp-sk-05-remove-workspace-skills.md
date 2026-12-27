---
title: "apps/web: the workspace loses its skills"
type: log
status: implemented
owner: R3
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-SK-05-remove-workspace-skills
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: the workspace loses its skills

## What changed

- **The workspace's old skill addresses go to `/admin/skills`** ([WP-SK-05, part 9](../../../architecture/frontend.md#wp-sk-05-part-9-the-workspace-loses-its-skills)): `/workspace/skills`, `/workspace/skills/create` and `/workspace/skills/[id]`.
- **The workspace has three tabs:** Models, Prompts and Tools. `workspaceCounts()` no longer counts skills.
- **The model editor offers approved skills only,** by name and description, never a draft or a disabled one.
- **The list of installed skills depends on who reads it.** An Admin or a Skill Approver gets every skill; anyone else gets the approved ones for the organisation or for a group they're in.
- **Two lines of help put right:** the ones under the model editor's Skills and Knowledge pickers told people to add things to workspace tabs that are gone. The Knowledge one was left behind by WP-UI-09, part 5.
- **Removed:**
  - from `types.ts`, the workspace's `Skill` type and its six calls (`listSkills`, `getSkill`, `createSkill`, `updateSkill`, `setSkillActive`, `deleteSkill`), with the fake's part of them;
  - the components only they used: `SkillList`, `SkillRow` and `SkillEditor`;
  - `lib/ui/skills.ts`, which read and saved skills as files.
- **Kept:** the groups' Skills permission switches, which an admin sets for the server's skills.

## Why

The owner's decision of 2026-12-18, plan (b) for Skills: remove `/workspace/skills` ("Yes to all"). Until now a skill had two homes, and one of them let any text be switched on without an approval. The owner's conditions put each removal on its own branch. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/workspace/` (`+layout.svelte`, `[tab]/`) | the redirects; no Skills tab, list, page or editor; the model editor's approved skills, with their test |
| `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`) | the workspace's skill calls removed; the installed skills listed by who reads them |
| `apps/web/src/lib/ui/components/` (`ModelEditor.svelte`, `WorkspaceTabs.svelte`, `workspace.test.ts`, three components and one test file removed) | three tabs; the two lines of help |
| `apps/web/src/lib/ui/` (`skills.ts`, `skills.test.ts`) | removed |
| `apps/web/src/app.d.ts` | no skill draft in the page's state |
| `apps/web/e2e/skills.spec.ts` | the browser tests |
| `docs/architecture/` (`frontend.md`, `web-data-contract.md`, `web-screens.md`, `design-system.md`), `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 8 at `3a8bc2e4`. Tests first, with the tests at `c50c4237` and part 8's code:

- `npx vitest run src/lib/ui/components/workspace.test.ts src/lib/data/fake.test.ts 'src/routes/workspace/[tab]/create/approved-skills.test.ts'`: 3 failed (the tab row's three tabs, the counts without skills, the approved skills alone) and 108 passed.
- `npx playwright test e2e/skills.spec.ts --project=desktop -g "old skill addresses|approved skills alone"`: 2 of 2 failed.
- **Who the skills are listed to,** at `c05c2027`: 1 failed (someone who manages none was given the draft and another group's skill) and 13 passed.

With the code:

- `npx vitest run`: 127 files, 838 tests passed.
- `npx playwright test e2e/skills.spec.ts e2e/knowledge.spec.ts e2e/icons.spec.ts`: 28 passed (desktop and tablet, 39.2s).
- svelte-check: 1596 files, 0 errors, 0 warnings. ESLint clean on the changed files, Prettier on `src` and `e2e`; the repo and neutrality checks exit 0 at each commit.
- **By hand, in Chromium** at 1280 px (light and dark) and 390 px: the model editor's picker takes an approved skill, nothing overflows and the console stays clear.

The full `just check` of this branch's tip is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **A redirect in each route's load,** before anything is read, as for Knowledge: an old bookmark lands on Skills, or at home for someone who may not open it, never on a 404.
- **The model editor reads the installed skills, so the list answers everyone.** Kept to Admins and Skill Approvers, it would have refused the editor's page to anyone else who may make a model. A second call for the picker alone would have said the same thing twice.
- **The picker's filter is not a security boundary.** The server must list each person only what reaches them, and check again when a model that names a skill is saved or used.
- **Tests of removed code go with it** (the skill components' suite, the skill files' tests and the fake's two tests of the old skills). This isn't a check weakened: what they tested no longer exists, and every test of what remains still runs.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-9-the-workspace-loses-its-skills) (part 9), the [web data contract](../../../architecture/web-data-contract.md) (the old calls removed; who the installed skills are listed to), [web screens](../../../architecture/web-screens.md) (built so far), the [design system](../../../architecture/design-system.md) (the help under a picker) and the [work log](../../README.md).

## Known limits and follow-ups

- An Admin or a Skill Approver is offered every approved skill in the model editor, one approved for a group they aren't in included.
- A model saved with one of the workspace's old skills has nothing to match in the picker; the fake keeps no saved models across reloads, so there are none.
- `wp/WP-UI-09-collections-on-server` changes the same create page and still counts skills in one test, so whichever is merged second needs that page's load joined by hand.
