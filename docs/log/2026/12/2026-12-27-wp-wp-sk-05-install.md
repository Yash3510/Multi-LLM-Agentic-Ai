---
title: "apps/web: installing a skill from the Skills page"
type: log
status: implemented
owner: R3
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-SK-05-install
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: installing a skill from the Skills page

## What changed

- **Install a skill** ([WP-SK-05, part 8](../../../architecture/frontend.md#wp-sk-05-part-8-installing-a-skill-from-the-skills-page)): the Skills page installs a skill from its folder or a zip, showing each step's result as it comes, up to the draft and its ledger entry. A refusal shows at its step and says nothing was installed.
- **Fixed: a dialog's close button tells its owner.** Closing the Approve dialog on a skill's page by its button left the page thinking it was still open, so pressing Approve again did nothing (in part 6, not merged). Esc and a press outside were fine.
- **The Skills table's last column keeps at least 280 px,** so a row no longer grows to a column of single words on a narrow screen.

## Why

The owner's approval of 2026-12-18 ("Yes to all"): "install from a folder or a zip, with each step's result" (§7.27). The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/admin/skills/InstallDialog.svelte`, `install.test.ts` | new: the dialog and its tests |
| `apps/web/src/routes/admin/skills/+page.svelte` | the button, the table read again in place, the last column's width |
| `apps/web/src/lib/ui/components/` (`Dialog.svelte`, `surfaces.test.ts`) | the close button's fix |
| `apps/web/e2e/skills.spec.ts` | an install in the browser |
| `docs/architecture/` (`frontend.md`, `web-screens.md`, `web-data-contract.md`, `design-system.md`), `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 7 at `8450992d`. Tests first:

- **The dialog's fix:** `npx vitest run src/lib/ui/components/surfaces.test.ts` without it: 1 failed, 8 passed (`expected [] to deeply equal [ [ false ] ]`).
- **The install dialog:** `install.test.ts` without the code: 4 of 4 failed. With it, `npx vitest run src/lib/ui/components/surfaces.test.ts src/routes/admin/skills src/routes/knowledge`: 8 files, 49 tests passed; `npx vitest run src/routes/admin src/lib/ui/components/surfaces.test.ts`: 9 files, 41 passed.
- `npx playwright test e2e/skills.spec.ts`: 10 passed (desktop and tablet).
- svelte-check: 1601 files, 0 errors, 0 warnings. ESLint and Prettier clean on the changed files; the repo and neutrality checks exit 0 at each commit.
- **By hand, in Chromium** at 1280 px (light and dark) and 390 px: a folder without `SKILL.md` refused, a zip as Finder makes it installed, and a fuller folder installed, opened and listed. Nothing overflowed, the console stayed clear, the button pressed kept the focus, and leaving by the draft's link left no dialog behind.

The full `just check` of this branch's tip is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **The dialog says how many findings there are, not each one.** A real skill can have dozens, and its approver reads them on its page.
- **Choosing starts the install.** Nothing is kept until the last step and a draft is only its installer's, so a second button would ask for the same thing twice.
- **Approving stays on the skill's page** (part 6), so nobody approves a skill from the dialog that installed it.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-8-installing-a-skill-from-the-skills-page) (part 8), [web screens](../../../architecture/web-screens.md), the [web data contract](../../../architecture/web-data-contract.md#skills), the [design system](../../../architecture/design-system.md) and the [work log](../../README.md).

## Known limits and follow-ups

- The install runs in the browser on stand-in data; the server's installer (WP-SK-02) must make every check itself.
- Choosing a folder on a phone or a real tablet was not tried (unverified); a zip is the way in where a browser offers files only.
- The steps' words, like the rest of the Skills pages, are English in every language.
