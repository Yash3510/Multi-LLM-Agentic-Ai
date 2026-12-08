---
title: "apps/web: the notices list, from the build"
type: log
status: implemented
owner: R3
updated: 2026-12-08
date: 2026-12-08
branch: wp/WP-UI-16-notices
pr: null
work_package: WP-UI-16
author: Pranay Munj
areas: [apps/web, tools]
tags: [4ce, log, frontend]
---

# apps/web: the notices list, from the build

## What changed

- **The notices list in the tools** ([WP-UI-16, part 1](../../../architecture/frontend.md#wp-ui-16-part-1-the-notices-list-from-the-build)): `tools/notices/notices.mjs` gives the list the notices page reads as well as `THIRD-PARTY-NOTICES.txt`'s text.
  - Each package the build ships, with where its source is: an https address from its manifest's repository, in any of the forms npm accepts, or else its homepage.
  - The bundled services under `deploy/third-party/`, each with its name, version and image from `VERSION`, its source from `SOURCE` and its `NOTICE` and `LICENSE` texts.
  - A build with no packages or no services fails, as web-screens.md asks, rather than ship an empty page.
- **Every copy a build ships:** packages were read once per name, so when two versions shipped, one had no notice. The app's `marked` 18.1.1 and the 17.0.6 inside `@tiptap/markdown` both ship, and only 17.0.6 was in `THIRD-PARTY-NOTICES.txt`. Each copy is now read by its folder and listed by version.
- **The build writes the list** as `third-party-notices.json` beside `THIRD-PARTY-NOTICES.txt`. The dev server serves the same path from the app's direct dependencies and the services, as it has no bundle.
- **The data contract:** `Notice` and `listNotices(fetch?)`. It reads the list from the app's origin and refuses one that doesn't load, or isn't shaped as notices, saying which. An entry's source must be https, as the page will link it.
- **The docs:**
  - The pitch demo's second person, in web-screens.md and frontend.md: the old wording said a second person can't sign in within the demo's page. They can, and the gap is who they are ([below](#a-second-person-in-the-demo-two-options)).
  - The owner's decisions of 2026-12-08, here and in `docs/state.md`. The state page now says steps 1 to 13 are merged.
- **The Pack Studio fix's full check** is recorded here, as its entry said it would be.

## Why

Step 14 of the build order: web-screens.md's `/admin/notices` lists "every bundled component with its version, licence and where to get its source, as §2.7 requires". The owner chose on 2026-12-08 to build the list from the app's own build files ("Yes, from the build"). Classification and skills stay deferred. The owner asked for no pull requests for now (2026-11-30), so this branch has none.

## Files

| Path | Change |
| --- | --- |
| `tools/notices/notices.mjs`, `notices.test.mjs` | the sources, every copy, the services and the list |
| `apps/web/vite.config.ts` | the build writes the list; the dev server serves it |
| `apps/web/src/lib/data/types.ts`, `fake.ts`, `fake.test.ts` | `Notice` and `listNotices` |
| `docs/architecture/frontend.md`, `web-screens.md`, `web-data-contract.md`, `docs/state.md`, `docs/log/README.md` | the docs, the decisions and the merged steps |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch (stacked on `fix/WP-UI-14-studio-polish` at `c89488f`, which is in the trunk's `577a9f2`). Tests first, each failing before its change:

- `notices.test.mjs`, a package's source in each repository form and from its homepage, none for a link that isn't https, the list's order and shape with the services read from their four files, and an empty side refused. Run with `npm --prefix apps/web exec -- vitest run --root . --dir tools`: failed (no source, no `noticesList`), then 7 passed.
- `notices.test.mjs`, two versions of one package each read: failed (only `a 1.0.0` and `b 1.0.0`), then the tools' 21 tests passed.
- `fake.test.ts`, the list read from `/third-party-notices.json` through the fetch given, and a malformed list (not an array, empty, an unknown use, a version that isn't text, a `javascript:` source), a 404 and no answer refused: failed (no `listNotices`), then `npx vitest run src/lib/data/` 119 passed.
- svelte-check 1569 files, 0 errors, 0 warnings; ESLint and Prettier clean on `vite.config.ts` and `src/lib/data/`.
- `npm run build` wrote `third-party-notices.json` (290.52 kB): 77 entries, 72 packages and 5 services, with `marked` at 17.0.6 and 18.1.1. Before the every-copy fix, the build gave 76 entries, with `marked` at 17.0.6 only. Every package has a source but `svelte-toolbelt`, whose manifest declares neither a licence nor a source.
- The dev server in its demo build (port 4314): `fetch('/third-party-notices.json')` answered 200 as `application/json`, with 21 entries: the app's 15 dependencies, the icon set its generator copies into the source, and the 5 services.

**The Pack Studio fix's tip, `c89488f`:** every `just check` recipe run directly (`just` isn't installed here), in a separate checkout set up as a fresh clone is:

- `lint`: 264 files already formatted, all checks passed, pyright 0 errors; `imports`: 14 contracts kept; `repo-check`, `neutrality`: nothing reported.
- `docs` (base `origin/wp/ADR-0035-pitch-demo`): exit 0. `licences`: 78 components, 114 files scanned, 5 bundled services.
- `test`: 807 passed, 97 deselected. `web-lint`: ESLint, Prettier and design lint clean, svelte-check 1569 files, 0 errors, 0 warnings. `web-test`: 117 files, 714 tests; tools 16 tests. `web-e2e`: 98 passed.

**Not run yet:** every `just check` recipe on this branch's tip; its results go in the next entry, as before. **Not run:** `just secrets` (gitleaks isn't installed here; see the trunk's CI below); the PostgreSQL, Redis and MinIO test sets.

## The owner's decisions (2026-12-08)

Asked through the reviewing session, the owner settled the five open items "as recommended":

1. **The QR codes on deliverables:** on hold. They need a new package, so the owner's OK and a licence check come first.
2. **Opening `/verify` signed out:** on hold until the backend's verification exists; the sign-in guard stays as it is.
3. **The pitch demo's snapshots:** on hold until CI has reference images for each platform; no CI change.
4. **A second person signing in during the demo:** two options below, for the owner to choose; neither is built yet.
5. **The ledger type for a pack signature:** `pack.sign` stays the proposal for WP-PK-03, as the [data contract](../../../architecture/web-data-contract.md) records; no backend change.

### A second person in the demo: two options

What happens today, checked on the demo build's dev server with a browser script:

- The run's starter is refused at the gate.
- Sign Out and signing in again with another email stay within the page, so the demo's data survives: the working pack is unchanged, and the run waits in the second person's approval queue.
- The second person can approve it ("Released by ravi"). Only a full page load resets the demo.

So the gap isn't the data but who the second person is. The fake's sign-in makes a new person from the email, named from the part before the @, always an admin, and never one of the demo's own people. Signing back in as `asha@example.org` makes a new person called "asha", not Asha Rao. The pitch demo's browser test stops at the starter's refusal.

- **Option A, sign in as the demo's own people.** The fake signs in as the demo's person with that email, keeping their id, name and access roles: Asha Rao, the 4CE Administrator, or anyone added on the People page. It makes a new person only for an email it doesn't know.
  - The presenter uses Sign Out and the sign-in page, as a real deployment works, and the test's step 3 goes on to the second person's approval.
  - It's a small change to the fake and the test, with nothing new on screen. The presenter types a second email and password on stage.
- **Option B, switch person from the user menu, in demo builds only.** The user menu lists the demo's people, and choosing one signs in as them at once, without the sign-in page.
  - It's quicker on stage.
  - It's a demo-only control in the shell, which other builds must never show: it stays behind the demo flag, with a test that it's absent otherwise. The demo also shows less of the real sign-in.

Either way the data lasts as long as the page: a full reload still resets the demo.

## The trunk's CI

CI on `577a9f2`, the merge of steps 7 to 13, failed on all three systems at `just secrets`. gitleaks found one thing in 1,044 commits: rule `generic-api-key` at `apps/web/src/lib/data/fake.ts:727`, commit `38a4f3d` (step 12, the ledger). That line is the fake ledger's checkpoint entry naming its signing key by a 64-hex id, stand-in data that the rule's entropy test reads as a key. The scan covers the whole history, so changing the line now can't clear it, and the trunk's history isn't rewritten. An ignore entry for the finding is an exception, so it waits for the owner (sent to the reviewing session). `secrets` runs before `test`, `web-lint`, `web-test` and `web-e2e` in `just check`, so those didn't run on CI for `577a9f2`.

## Decisions

- The list is the build's own output, not stand-in data, so the fake reads it from the app's origin as any source would.
- A source is kept only as an https address. npm's repository shorthands map to their hosts, then the homepage is tried, and otherwise there is no source rather than a guess.
- A package that declares no licence keeps "unknown", as its manifest leaves it, rather than a licence read off its text.
- A service's version is the first word with a digit in `VERSION`'s second line ("Grafana 13.2.3 (OSS)" gives "Grafana (OSS)", "13.2.3"), as that line is free text.
- `THIRD-PARTY-NOTICES.txt` keeps to the packages; the services' notices travel in `deploy/third-party/` as before.

## Known limits and follow-ups

- The page itself (part 2): the table, rows that open to the text, the admin link, and the loading and error states.
- `svelte-toolbelt` 0.10.6 declares neither a licence nor a source in its manifest; its licence file ships, and the list shows "unknown" and no source.
- The dev server's list holds the app's direct dependencies only; the build lists every copy it ships.
- The trunk's CI stays red until the gitleaks finding is settled; gitleaks can't run here, so local checks can't catch the next one.
