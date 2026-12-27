---
title: "apps/web: outside images in answers, and people who share a name"
type: log
status: implemented
owner: R3
updated: 2026-12-27
date: 2026-12-27
branch: fix/WP-UI-15-outside-images-and-namesakes
pr: null
work_package: WP-UI-15
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: outside images in answers, and people who share a name

## What changed

- **An answer loads nothing from another host** ([the fix](../../../architecture/frontend.md#fix-outside-images-in-answers-and-people-who-share-a-name)). A picture in it shows as a link, "Image: " and the picture's text, and nothing is fetched until a person presses it. One function draws every answer, so this holds in the chat, the run view, the audit sheet, the sign-off panel, the details panel and channel messages.
- **The Access roles tab's dialogs give the person's email:** Edit roles under its title, Lock and Unlock in the line under their question.

## Why

Both gaps came up in earlier work. The first was found while building [a skill's page](2026-12-26-wp-wp-sk-05-skill-page.md#known-limits-and-follow-ups): opening an answer with a picture in it told the picture's website that someone was reading. The second was found while connecting People to the server, on a branch not merged yet: with two people of one name, an Admin could change or lock the wrong one.

The owner asked for both to be fixed on 2026-12-27, before the server's first real answers. Neither needs the backend, so the branch starts from `4ce-core` (`5c7b6c59`) and can be merged on its own. No pull request, as the owner asked (2026-11-30).

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/ui/markdown.ts`, `markdown.test.ts` | a link where a picture was; the tags and attributes an answer may keep |
| `apps/web/src/lib/ui/components/AccessList.svelte`, `access-list.test.ts` | the person's email in the three dialogs |
| `apps/web/e2e/outside-images.spec.ts` | a message with outside pictures asks no other host for anything |
| `docs/architecture/` (`frontend.md`, `web-screens.md`, `design-system.md`, `web-data-contract.md`), `docs/state.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch. Tests first, each failing before its change:

- **Answers** (`926f8693`). `npx vitest run src/lib/ui/markdown.test.ts`: three of the four new tests failed on the old code; the fourth passes on both, as it guards what must stay. After the change, 23 passed. `npm run e2e -- e2e/outside-images.spec.ts --project=desktop --project=tablet`: failed on the old code, with no link where the picture was; then 2 passed.
- **The dialogs** (`ca6e15c5`). `npx vitest run src/lib/ui/components/access-list.test.ts`: the new test failed, with no dialog described by the email; then 5 passed.
- **Answers people already see look the same.** All 737 texts in the demo data came out byte for byte as before.
- **By hand in Chromium,** with a local server standing in for the other website. On the old code, opening one answer fetched 6 files from it in the chat and 6 more on the audit sheet. On the new code, nothing. The links open in a new tab and don't hand over the opener. The dialogs name the person by their email, with nothing cut off, in light and dark at 1280 px and at 390 px.
- **Notes never had the gap.** A model's rewrite of a note goes through the notes' own editor. With the same kinds of address in the rewrite, the browser asked for nothing while it streamed in, on the notes list, or when the note was opened again.
- **A link alone tells its host nothing.** In Chrome 159, started in a throwaway profile on a page with one outside link, the link's host was never looked up, while an address the page did ask for was. Other browsers weren't tested.
- **The whole branch** (`94eeb986`; only this entry changed after it). `just` isn't installed here, so each recipe of `just check` was run directly: all 18 exit 0. pytest 808 passed, 97 deselected; 127 files, 843 unit tests; the web tools' 21; svelte-check 1,597 files, 0 errors; 127 browser tests. A first run, on `24c697bf`, failed the licence gate alone, because the check folder still held two Python packages of another branch. With the packages installed as CI does (`uv sync --all-packages --locked`), it passes.

**Not run:** `just secrets` (gitleaks isn't installed here); the PostgreSQL, Redis and MinIO test sets, as nothing on the server changed.

## Decisions

- **A link, rather than nothing.** The reader still sees that the answer had a picture, and can open it on purpose.
- **A list of what an answer may keep, rather than of what is dangerous.** Something nobody thought of is then dropped, not let through. Bold and italics written as HTML (`<b>`, `<i>`) lose their style and keep their text; markdown's own work as before.
- **The email, rather than another detail.** It is what the person signs in with, so no two accounts in an organisation share one.

## Docs updated

`docs/architecture/frontend.md` (the fix, and what the skill page's part said was open), `web-screens.md` (the chat and People), `design-system.md` (answers draw no picture; the access roles list), `web-data-contract.md` (an answer's markdown), `docs/state.md` and `docs/log/README.md`.

## Known limits and follow-ups

- The app sets no content security policy. The server could send one once it serves the UI, as a second lock.
- An answer can still write a button that looks like a citation chip, with words of its own, for a source the run doesn't have. It could before this change too.
- A picture written into the answer itself (a `data:` address) isn't drawn, and its link has no address.
- The workspace's Models list draws a model's picture from whatever address its data gives. No stand-in model has one. When models come from the server, that address must be one of its own.
- A group's Users tab shows a person's email only on hover, so two people of one name look the same there. Groups are still stand-in data.
- The line under Lock's question is the light grey every such dialog uses (`#9b9b9b`, 2.78:1 on white), which [ADR-0041](../../../adr/0041-exact-match-look.md) accepts for muted text. It now carries the email.
