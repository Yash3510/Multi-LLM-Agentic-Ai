---
title: "apps/web: installing a skill on the fake"
type: log
status: implemented
owner: R3
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-SK-05-install-data
pr: null
work_package: WP-SK-05
author: Pranay Munj
areas: [apps/web]
tags: [4ce, log, frontend]
---

# apps/web: installing a skill on the fake

## What changed

- **`installSkill`, step by step** ([WP-SK-05, part 7](../../../architecture/frontend.md#wp-sk-05-part-7-installing-a-skill-on-the-fake)): a skill's folder or its zip is validated and scanned, its permissions and packages are checked, and it's left as a draft with its `skill.install` entry. A refusal comes at the step that finds the fault, and nothing is kept.
- **What a skill may do** also says whether it reads documents and which tools it calls. A test that hasn't run says so.
- **The stand-in skills are in the open format.** Their names weren't ones it allows ("Cite sources" is now `cite-sources`), and what each is and asks for is now read from its files by the installer's own checks.

## Why

§7.27, steps 1 to 5, and the owner's approval of 2026-12-18 ("Yes to all"): install from a folder or a zip, with each step's result. The install dialog (part 8) needs this data first. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `apps/web/src/lib/data/skill-install.ts`, `zip.ts` and their tests | the installer's checks, and reading a zip |
| `apps/web/src/lib/data/` (`types.ts`, `fake.ts`, `fake.test.ts`) | `installSkill`, the wider permissions, the stand-ins in the open format |
| `apps/web/src/lib/as-written.ts` and its test, `apps/web/src/lib/ui/markdown.ts` and its test | the rule for unseen characters, on its own so the scan can use it |
| `apps/web/src/routes/admin/skills/` (`words.ts`, `[skillId]/+page.svelte` and the tests) | documents and tools in words, a finding shown as written, "Not run" |
| `apps/web/e2e/skills.spec.ts` | the stand-ins' new names |
| `docs/architecture/frontend.md`, `web-data-contract.md`, `docs/log/README.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, stacked on part 6 at `6f9c93e7`. Tests first, with the tests at `d7dc32c3`:

- `npx vitest run src/lib/data src/routes/admin/skills` without the code: 12 failed, and `zip.test.ts` and `skill-install.test.ts` couldn't load. With the code, `npx vitest run src/lib/data src/routes/admin`: 14 files, 217 tests passed.
- `npx playwright test e2e/skills.spec.ts`: 8 passed (desktop and tablet).
- svelte-check: 0 errors, 0 warnings. ESLint and Prettier clean on the changed files; the repo and neutrality checks exit 0 at each commit.
- **Real zips:** one made by `ditto`, as Finder makes them, and one by `zip` give the same two files and the same findings.
- **The front matter reader against a real one:** 400,000 random front matters, full of quotes, anchors, braces, nesting and comments, went through this reader and PyYAML 6.0.3. It accepted 134,083; PyYAML also reads 70,782 of those, and in none of them is there a host asked for that the reader doesn't show. Writing the comparison had shown one gap first: hosts a level further in (`network:`, then `hosts:`) went unseen. That is fixed, with a test.
- **Crafted files:** 16 patterns, each repeated to 5 MB, scan in 361 ms at most.

The full `just check` of this branch's tip is recorded in the entry that ends this stack, `docs/WP-SK-05-state`.

## Decisions

- **The open format's own rules for names and descriptions,** read from its published specification on 2026-12-26, rather than looser ones. A name with only lower-case letters, numbers and hyphens can't imitate another with a look-alike letter.
- **Refuse what can't be read.** The browser has no YAML library, and adding one needs the owner's OK. The small reader refuses any line it doesn't understand, rather than skipping it.
- **A request counts wherever it's written,** so `network: none` at the top can't cover for a host further down.
- **Each permission is one word.** The approver reads them in one line, so a "host" such as "example.org, checked by 4CE" is refused.
- **Stricter than the format for now:** code sits only in `scripts/`, and a skill that needs packages is refused until WP-SK-02 can install them offline.

## Docs updated

[Frontend](../../../architecture/frontend.md#wp-sk-05-part-7-installing-a-skill-on-the-fake) (part 7), the [web data contract](../../../architecture/web-data-contract.md#skills) and the [work log](../../README.md).

## Known limits and follow-ups

- These checks run in the browser on stand-in data. The real installer (WP-SK-02) must make its own, on the server, and trust none of these.
- Limits of 100 files, 5 MB and text files only are stand-ins: a skill with a DOCX template or an image is refused until WP-SK-01 settles the format.
- Only `requirements.txt` is read for packages; a script that imports one without naming it there isn't noticed.
- Installing a skill that's already there is refused. Updating one, with its permission diffs, is the Phase 3 package's.
- A skill's tests are listed, not run.
