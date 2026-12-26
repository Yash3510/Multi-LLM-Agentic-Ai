---
title: "apps/web: a skill's page"
type: log
status: implemented
owner: R3
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-SK-05-skill-page
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: a skill's page

## What changed

- **`/admin/skills/[skillId]`** ([WP-SK-05, part 5](../../../architecture/frontend.md#wp-sk-05-part-5-a-skills-page)), read-only for now: where the skill came from, how far its approval is, what it may do and what the scan found, then tabs for its instructions, files, tests, versions with full hashes and ledger entries. The Skills page's names open it.
- **Every file can be read,** not only listed: `getInstalledSkill` now gives each file's text.
- **`renderUntrusted`** shows markdown nobody has vouched for as text with its structure alone: headings, lists, quotes and emphasis. HTML, links, images, link definitions, tables, code and entities stay as typed.
- **`asWritten`** shows a character that draws nothing, or reorders a line, by its number, such as `{U+200B}`. The page shows every file through it.

## Why

An approver decides on a skill by reading it, and the skill may be written to mislead them. So its text can't run anything, contact another host, lead out of the app or hide a line from the person reading it (web-screens.md: "rendered as untrusted content"; §7.27, prompt-injection checks). The approved plan named `renderMarkdown` for this page; it turned out to let remote images, styles and forms through, so the page has a stricter renderer. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/routes/admin/skills/[skillId]/` (`+page.svelte`, `skill.test.ts`) | the page and its tests |
| `apps/web/src/lib/ui/markdown.ts`, `markdown.test.ts` | `renderUntrusted` and `asWritten`, and their tests |
| `apps/web/src/routes/admin/skills/` (`+page.svelte`, `words.ts`, `words.test.ts`) | names open the page; the front matter told from the instructions |
| `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`) | each file's text |
| `apps/web/e2e/skills.spec.ts` | the browser test |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `web-screens.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 4 at `571ba5f3`. Tests first, with the tests at `12fd5da6`:

- `npx vitest run src/lib/ui/markdown.test.ts src/routes/admin/skills src/lib/data/fake.test.ts` with part 4's code: 13 tests failed, and `skill.test.ts` failed to load (there was no `./+page.svelte`). With the code: 5 files, 134 tests passed.
- **The first renderer, a draft that never reached a commit, hid text in five ways,** found by putting a marked word in each of 15 places markdown can lose it: a link's title, a mail link's body, a code block's label, a table's cell past the last column and a second definition of one link. The committed one shows it in all 15 (a throwaway test on this branch); `markdown.test.ts` keeps those five kinds but the mail link, with a comment, a hidden element, a link definition and a task.
- `npx playwright test e2e/skills.spec.ts`: 6 passed (desktop and tablet).
- svelte-check: 0 errors, 0 warnings. ESLint, Prettier and the design lint clean on the changed files; the repo and neutrality checks exit 0 at each commit.
- The page was looked at on the demo data at 1280 px, with a file open, and at 390 px: nothing overflows and the console is quiet.

The full `just check` of this branch's tip is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **Left as typed rather than dropped:** a dropped comment would hide from the approver what the model will read.
- **No links in a skill's text:** the address shows instead, so nothing sits behind a word and nobody is a click away from a page the skill chose.
- **The front matter stays in both views,** as written, since a line the page doesn't know could sit in it.
- **What the scan found sits above the tabs,** so a flag is seen without opening anything.
- **Long lines wrap in a file as written,** so nothing sits out of sight to the side.
- **The joiners Indian scripts need and the two characters that pick an emoji's form stay as they are,** so real text reads as it should. Hidden text made only of those would not show here.
- **The answers' renderer is unchanged:** tightening it touches every answer, so it's a change of its own.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-5-a-skills-page) (part 5), the [web data contract](../../../architecture/web-data-contract.md#skills) (each file's text), [web screens](../../../architecture/web-screens.md) (`/admin/skills/[skillId]`, built so far) and the [work log](../../README.md).

## Known limits and follow-ups

- **`renderMarkdown` lets a remote image, a style address and a form through,** and the app sets no content security policy. An answer that quotes such markdown makes the reader's browser contact that host when it's shown. Checked on this branch with a throwaway test; it predates this work. A separate change, for the owner to schedule.
- A skill's tests don't run live yet; the skills service will run them (WP-SK-04).
- One version per skill until the Phase 3 package brings updates and their permission diffs.
