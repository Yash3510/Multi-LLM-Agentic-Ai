---
title: Design system
type: architecture
status: planned
owner: R3
updated: 2026-12-27
covers:
  - apps/web/src/lib/ui/
tags: [4ce, architecture, frontend]
---

# Design system

The 4CE design system: tokens, type, shape, depth, motion, states, icons and the rules that keep them consistent. It is decided in [ADR-0035](../adr/0035-frontend-foundations.md). Everything here is **planned**: no code exists yet. All values are our own; nothing is taken from the upstream project (master plan §2.4).

The bar is set above today's UI. It keeps the calm, slow, premium feel that was approved, and it makes "a checker finds nothing inconsistent" something CI enforces rather than something remembered.

## Principles

1. **Roles, not colours.** Components use semantic tokens (`ink-2`, `line-1`, `caution`), never palette steps or hex values. A lint rejects anything else.
2. **One meaning per colour.**
   - Violet means an agent is working, or keyboard focus.
   - Ink means a human decision.
   - Green, amber and red mean the Rule Engine's PASS, REVIEW and FAIL.
3. **Opaque and flat.** No glass, blur, sheen or gloss. Depth comes from surface steps, hairlines and soft shadows. [ADR-0043](../adr/0043-soft-glass-surfaces.md) (proposed) allows glass on floating surfaces, from the glass tokens only.
4. **Calm motion.** Named durations, no overshoot, no scale bumps, one moving thing per region. Motion means something changed; it is never decoration.
5. **Every state, every time.** No component ships without all of its states, light and dark, reduced motion, Hindi and print.
6. **Numbers are identical everywhere.** One format module, so a receipt, a ledger row and a printout show the same string.

## Tokens

**Three tiers:**

1. **Primitives** (`--ref-*`, OKLCH): never used by components.
2. **Semantic roles,** exposed through Tailwind's `@theme` with the default palette switched off.
3. **Component aliases,** which only point at semantic roles, e.g. `--rail-wire: var(--color-line-control)`.

**Themes** swap the semantic values under `<html data-theme>` with `color-scheme` set. The options are system, light and dark.

**A measured value two places use,** and that isn't on the primitives' ramp, is named once in `theme.css`, beside the roles. `--prose-light` is the light theme's answer prose ink: the light theme's `--color-prose` points at it, and so does the audit sheet, which keeps it in either theme.

### Neutrals: one graphite family

Hue 280 at chroma 0.012 or less, so violet belongs to the same family. Every value is in the sRGB gamut.

| Role             | Light              | Dark               | Use                                              |
| ---------------- | ------------------ | ------------------ | ------------------------------------------------ |
| `surface-page`   | `#f9f9fb`          | `#111114`          | App background                                   |
| `surface-raised` | `#ffffff`          | `#19191d`          | Cards, panels                                    |
| `surface-sunken` | `#f3f3f6`          | `#0d0d10`          | Wells, table headers, read-only fields           |
| `surface-hover`  | `#ededf0`          | `#232428`          | Row and quiet-button hover                       |
| `line-1`         | `#e2e3e6`          | `#2a2b2f`          | Hairlines, card borders                          |
| `line-2`         | `#d2d2d6`          | `#37373d`          | Hover and emphasis borders                       |
| `line-control`   | `#8b8c92` (3.35:1) | `#707179` (3.61:1) | Inputs, checkboxes, the rail's not-reached rings |

### Text

| Role           | Light     | Dark      | Contrast on raised                      |
| -------------- | --------- | --------- | --------------------------------------- |
| `ink-1`        | `#1c1c23` | `#eff0f3` | 16.9:1 / 15.4:1                         |
| `ink-2`        | `#4e4f56` | `#bcbdc3` | 8.15:1 / 9.35:1                         |
| `ink-3`        | `#676870` | `#9d9ea4` | 5.54:1 / 6.56:1                         |
| `ink-disabled` | `#9d9ea2` | `#626368` | Disabled controls only (exempt in WCAG) |

**`ink-3` is the lightest colour allowed for any text,** placeholders and meta text included. A CI test measures every text token on every surface token and fails anything under 4.5:1. The exception is 3:1 for text of 24 px or more, or bold text of 18.66 px or more.

### Violet: live work and focus

| Role          | Light              | Dark               | Use                                                |
| ------------- | ------------------ | ------------------ | -------------------------------------------------- |
| `accent`      | `#7644d9` (5.83:1) | `#af99fb` (7.32:1) | Working state, focus ring, current selection edge  |
| `accent-head` | `#7644d9`          | `#d8d1fc`          | The moving light's head on the stage rail          |
| `accent-tail` | `#a38af2`          | `#8862e5`          | The trailing streak only                           |
| `accent-soft` | `#f0eefe`          | `#282041`          | Selected rows (accent text on it: 5.10:1 / 6.39:1) |

**One glow, and only on the moving light's head:** `0 0 3px` of accent, at 22% in light and 30% in dark. Nothing else glows.

**No violet gradients, washes or backgrounds.** Text selection is accent at 14%. The human gate is always ink, never violet.

### Verdicts and status

These follow the Rule Engine (master plan §7.9).

| Role      | Meaning                                        | Light text / mark / soft          | Dark text / mark      |
| --------- | ---------------------------------------------- | --------------------------------- | --------------------- |
| `ok`      | PASS, released, canary blocked                 | `#1f744f` / `#06915f` / `#e3faed` | `#61d19a`             |
| `caution` | REVIEW, reservation, sent back, needs a person | `#995515` / `#c77618` / `#fef4e0` | `#f5b75b` / `#ed9e2f` |
| `stop`    | FAIL, error, invalid input, chain broken       | `#ba1e20` / — / `#feefef`         | `#f68482`             |

- **Every status is a glyph plus a word, never colour alone.** NO DATA uses its own dashed glyph and the word, in ink.
- **The Rule Engine's words map to their marks in one place:** `StatusMark`'s `RULE_VERDICTS` takes `PASS`, `REVIEW`, `FAIL` and `NO DATA`, as the data contract carries them, to the mark each draws.
- **Diffs:** additions use `ok-soft` with `ok` text; deletions use `stop-soft` with `stop` text and a strike-through.
- **File types are neutral tags** with a Phosphor file icon. They never borrow verdict colours.

## Type

**Self-hosted fonts, the same on every host,** with nothing system-first:

- **Inter** variable (weights 400, 500 and 600 only) for UI and prose.
- **IBM Plex Mono** for hashes, ids, commands and code.
- **Noto Sans** per Indian script, as woff2 subsets with `unicode-range`, so only the scripts in use download. Their metrics are overridden to line up with Inter.

| Step      | Size / line height | Weight    | Use                                                                      |
| --------- | ------------------ | --------- | ------------------------------------------------------------------------ |
| `micro`   | 11 / 16            | 500       | Eyebrows, rail labels, tags (uppercase with 0.06em tracking, Latin only) |
| `caption` | 12 / 16            | 400       | Meta text, receipt pills, secondary table text                           |
| `small`   | 13 / 20            | 400       | Dense tables, side columns, secondary buttons                            |
| `ui`      | 14 / 20            | 400 / 500 | Controls, inputs, menus                                                  |
| `body`    | 15 / 24            | 400       | Chat prose                                                               |
| `title`   | 17 / 24            | 600       | Panel titles                                                             |
| `heading` | 20 / 28            | 600       | Page titles                                                              |
| `figure`  | 28 / 32            | 600       | KPI numbers (tabular)                                                    |

**Nothing below 11 px or above 28 px inside the app.**

**Indian scripts:** no uppercase and no letter-spacing (both break conjuncts), and 0.15 more line height. Text is truncated by grapheme cluster, never in the middle of one.

## Numbers, units, times and hashes

**One format module (`lib/ui/format`), used everywhere.**

- **Figures:** tabular and lining figures in the UI; prose keeps proportional figures.
- **Units:**
  - A narrow no-break space separates number and unit: `3.7 s`, `4.5 mm/s`, `20 drop/min`.
  - Units are shown exactly as the pack gives them, never re-derived in the browser.
  - A true minus sign; `±` for tolerances; `≤` and `≥` for limits.
- **Durations:** one decimal under 10 s, whole seconds under 60 s, then `1 min 05 s` and `1 h 05 min`.
- **Numbers:** `Intl.NumberFormat` in the user's locale, en-IN by default (`1,23,456`). `₹` for money, with no implicit exchange rate.
- **Hashes:** 8 hex characters plus `…` wherever space is tight. The full 64 in detail views and print, in groups of four, always copyable.
- **Times:** the viewer's time zone, named on records (`14:05 IST`). ISO 8601 in exports.
- **Ids in addresses:** an id goes into a link encoded as one path segment (`encodeURIComponent`), and `Link` puts only the base path in front (`appHref`), so an id reaches its page exactly as the server gave it, whatever it holds.
- **Tables:** numeric columns are right-aligned, with fixed decimals per column and the unit in the header.

## Space, density and radii

**Spacing:** 2, 4, 6, 8, 12, 16, 20, 24, 32, 40 and 48 px, and nothing else.

**Insets are tokens,** so alignment is structural: `inset-card` 16, `inset-panel` 24, `inset-row` 12.

**Densities,** set with `data-density` on any region:

| Density     | Row height          | Used for                              |
| ----------- | ------------------- | ------------------------------------- |
| comfortable | 40 px               | Chat and approval                     |
| default     | 32 px               | Lists                                 |
| compact     | 28 px, `small` type | Rules, observations and ledger tables |

Hit targets stay at least 24 × 24 px in every density.

| Radius    | Value | Used for                                                         |
| --------- | ----- | ---------------------------------------------------------------- |
| `panel`   | 20    | Docked panels, dialogs, sheets                                   |
| `card`    | 16    | Cards in the flow, popovers, menus                               |
| `inset`   | 12    | Wells inside cards, text inputs, KPI tiles, code blocks          |
| `control` | 8     | Buttons, icon buttons, chips, tags, row hover shapes, thumbnails |
| `tight`   | 6     | Inline code, diff marks, checkboxes                              |
| `pill`    | full  | Status labels only                                               |

**When one rounded shape sits inside another,** the inner radius is the outer radius minus the padding between them. No other values are allowed.

**The polish pass (WP-F-10)** softens these on its branch: buttons, filters and search fields go `pill`, and these radii join the scale.

| Radius     | Value | Used for                                  |
| ---------- | ----- | ----------------------------------------- |
| `menu`     | 18    | Menus and popovers                        |
| `composer` | 28    | The message composer                      |
| `checks`   | 18    | The "What was checked" card under answers |
| `row`      | 12    | Rows inside menus and lists, sidebar rows |
| `tile`     | 10    | Icon buttons and their hover tile         |

**Soft glass (WP-F-11)** makes `inset` 14 and `panel` 24 on its branch; the details panel under an answer uses `panel`, with pill tabs.

Search fields sit in a flat tint with a hairline ring (`--field-inset-fill`, `--field-inset-edge`); the pass adds no shadows.

## Depth: opaque only

| Level | Use                  | Light                                                              |
| ----- | -------------------- | ------------------------------------------------------------------ |
| `e0`  | Cards in the flow    | `line-1` border, no shadow                                         |
| `e1`  | Hover, raised        | `line-2` border + `0 1px 2px` ink/4% + `0 4px 12px -6px` ink/10%   |
| `e2`  | Popover, menu, peek  | `line-1` border + `0 2px 4px` ink/4% + `0 16px 32px -12px` ink/18% |
| `e3`  | Docked panel, dialog | `0 1px 3px` ink/6% + `0 24px 56px -20px` ink/26%                   |

- **Dark mode** carries depth mainly through lighter surface steps, plus a one-pixel top hairline at white/4%, with shadows at twice the alpha.
- **The scrim is a flat colour.** It takes the page's dark tone (graphite at lightness 0.18) at 45% opacity in light and 65% in dark.
- **Banned by lint:** `backdrop-filter`, `filter: blur`, translucent white panels, sheen gradients and glossy inner highlights.
- **Soft glass (WP-F-11, [ADR-0043](../adr/0043-soft-glass-surfaces.md), proposed)** changes this on its branch. A surface that floats over content (menu, popover, dialog, composer, top bar) may use the `glass` rule from `tokens/glass.css`: a fill at 72 to 86 % of its surface colour, `blur(20px) saturate(1.4)` behind it and a one-pixel top highlight. A surface in the flow takes the soft fill and highlight only. No coloured glow, wash or gradient sits behind any surface, and the fill is opaque where blur is missing or reduced transparency is asked for.

## Motion

| Token        | Duration | Used for                                                      |
| ------------ | -------- | ------------------------------------------------------------- |
| `instant`    | 100 ms   | The few controls the running app times at 100 ms              |
| `interact`   | 150 ms   | Hover, press and focus, the same in and out (ADR-0042)        |
| `quick`      | 160 ms   | Icon swaps                                                    |
| `base`       | 240 ms   | Tooltips, chips, panels                                       |
| `calm`       | 360 ms   | Cards entering, popovers, expand and collapse                 |
| `slow`       | 560 ms   | Docking panels, dialogs, page crossfades                      |
| `deliberate` | 900 ms   | Rail state changes: ring closing, mark drawing                |
| `handover`   | 1900 ms  | The rail light's travel (unchanged)                           |
| `ambient`    | 3800 ms  | The violet light pass and the status line's dwell (unchanged) |

**Easings:**

| Easing        | Curve                            | Used for                                                  |
| ------------- | -------------------------------- | --------------------------------------------------------- |
| `ease-out`    | `cubic-bezier(0.22, 1, 0.36, 1)` | Anything arriving                                         |
| `ease-standard` | `cubic-bezier(0.4, 0, 0.2, 1)` | Hover, press and focus                                    |
| `ease-in-out` | `cubic-bezier(0.45, 0, 0.25, 1)` | Moving between two resting states (also the logo's curve) |
| `ease-exit`   | `cubic-bezier(0.4, 0, 1, 1)`     | Anything leaving                                          |
| linear        | —                                | Continuous loops only                                     |

**Exits take about two thirds of the entrance's time.** Staggers are 40 ms, for at most 8 items. Copy feedback holds for 1600 ms.

**Rules:**

- **Shape of motion:**
  - No overshoot and no springs.
  - No element scales above 1 or below 0.96. Entrances are opacity plus at most 8 px of movement.
  - No blur in transitions. No rotation, except the logo mark turning 120° under a hovered card (ADR-0042).
- **One moving thing per region at a time.**
- **Expand and collapse** always animate `grid-template-rows` from `0fr` to `1fr` at `calm`. Nothing jumps in height.
- **The signature motions are the only expressive ones,** and they live in one module: the rail handover, the working dots, the ring closing, the mark drawing, the violet light pass and the logo.
- **Every new motion is previewed in the real app,** on a route with a scrubber, before it is built.

**Reduced motion:** one switch, fed by the system setting or a per-user setting, drives both the CSS variables and every Svelte transition.

- Nothing moves or scales.
- Crossfades are 120 ms or less.
- Loops stop on a meaningful still frame. For example, a working stage shows six still violet dots.

## States

**Every component handles all of these,** and the `/ui` route shows each of them:

| State              | Treatment                                                                                                                   |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| default            | —                                                                                                                           |
| hover              | Hover surface, `line-2` border, in 150 ms; a card may lift 1 px with a soft shadow where the running app does (ADR-0042)    |
| focus-visible      | 2 px `accent` outline, offset 2 px; inset inside scroll areas and table rows                                                |
| active             | One surface step darker for 100 ms; no scale                                                                                |
| selected / current | `accent-soft` fill, a 2 px accent edge, `ink-1` text                                                                        |
| disabled           | `ink-disabled` text and `line-1` border. Still focusable when a tooltip explains why. Never whole-component opacity.        |
| loading            | The label stays and a six-dot ring leads it; the width is locked. Appears only after 300 ms; shows elapsed time after 10 s. |
| empty              | A static signature icon, a one-line title and one line saying what was checked. At most one action.                         |
| error / invalid    | `stop` border plus a message with an icon below it, wired up for assistive technology                                       |
| read-only          | Sunken fill, a copy affordance, and a "sealed" icon on ledger, audit and released items                                     |

**Errors from the server** show the server's own message. The sign-in card shows it on the form that sent the request. A failed sign-out (which leaves the person signed in) and an admin settings panel that can't be read or saved show it as an error toast.

**The first-account form** is the sign-in card on a server with no account: the setup code first, focused, then name, email and password. The line under the heading says where the code comes from, in `gray-600`, or `gray-400` in dark. A blank code, or a refusal that names a field, marks that field; any other refusal marks the password.

**The sign-up form** is the same card, reached by "Create an account" under the sign-in button, where the server takes sign-ups: name, focused, then email and password. A refusal marks its field as on the first-account form; one that turns the card into that form, because the server has no account yet, marks the setup code. Following the link to the other form clears the last message. In dark, the link takes the heading's colour and the question before it `gray-400`.

**The sign-up switch** is New Sign Ups in Settings, under Admin, Authentication. Where the server's own setting keeps sign-up off, an information row under the switch says so, as the switch can't change that.

**The base models** come from the server in a dev build and can take minutes while a model loads. The new-model page opens without them, and its Base Model picker says "Loading…" until they arrive, then "No results found" where there are none. The leaderboard shows the rated models by their IDs while it waits, or "Loading…" where none are rated. A list the server refuses shows its message as an error toast on each screen that reads it.

**4CE's own states:**

- **Working:** violet dots and the light pass.
- **Decided:** an ink ring with a tick for released, or a dash for withheld.

**Rail labels** are the plan's role names, uppercase in `micro` type: PLANNER, ANALYST, AUTHOR, CHALLENGER and SIGN-OFF. Reader's work shows in the status line. The audit record's decision row is labelled Sign-off too.

**On the run view** (`/runs/[runId]`) the rail's reached nodes are tabs: the open stage takes the faint tint the details panel's tabs show under the pointer, and its detail opens below on the details panel's surface, a soft fill around one raised body. Until the person picks a stage, the open one follows the rail's light, so the detail never runs ahead of the rail. ←/→ move between the nodes, Home and End jump, Enter opens one; a node not reached is disabled. In the chat the rail is unchanged. A stage's detail gives its lines with their time in mono, each try under a TRY label when a stage ran more than once, and verdicts as a word (PASS, REVIEW, FAIL) in mono, coloured, never colour alone.

**The evidence viewer** draws each observation as a box with a numbered ink tab at its corner, dashed when it was read unsure and not yet verified, over the page image, which keeps its own aspect ratio. The list beside it gives each observation's number, label, value and confidence, with the dashed glyph and "check" in caution when unsure and not yet verified. The selected box takes the focus ring and its row the tint. A quiet toolbar above the page has page navigation (caret icon buttons around "Page n of m", for evidence with more than one page) and, at its end, zoom (minus and plus around "Zoom n%", which names itself so it is never read as a confidence). Zoomed in, the page scrolls inside its frame, which keeps the page's fit size; the frame is a region named for its page and zoom, and takes the focus ring when it has focus. Under a row, lined up with its label, sits Verify (a small secondary button) or, once verified, who verified it and when in `ink-3` with the `check` glyph on its first line. Beside Verify, Correct opens a form under the row: Value, Unit from the parameter's units, then Save and Cancel, with a refusal on its field. A corrected row says who corrected it and when, and what was read. When the form closes, after Cancel or Save, focus goes back to its row.

**The file card** is one outlined box on the raised surface: the kind's file icon, the name in ink, then a neutral mono type tag, the size (in steps of 1024 with one decimal, such as 180.0 KB, as a collection's documents table writes it too), the hash prefix once the hash is known, the classification and, until the file is ready, its state (red when it failed). A note may follow, such as why it failed. A released run's deliverables sit under the receipt's labels; an upload's card follows its file through ingest.

**A list of steps** (installing a skill) has one row per step, in order. The step at work has the six dots, an ended one a grey tick and its result under its name, and a refused one a red cross with why in words and what was kept. Steps not reached yet are quiet. Each row holds the room its result takes, so nothing moves as the steps end.

**The Receipt tab**, last in the details panel, lists the sealed record as label and value: the fingerprint and the pack hash short, each with Show all (whole, in groups of four) and Copy, the decision with its time zone, then the classification, pack, models, skills, external connections, ledger entry and working time.

**Return** in the sign-off panel swaps the typed word for a reason field ("Why it goes back"), focused, with Cancel and Return it, which stays disabled until a reason is written. A returned run's Sign-off node notes `returned` with the withheld dash, the returned glyph. The run view's Sign-off stage and a line under the chat's answer, in the status line's grey, give the reason.

**The status line** says "Connection lost. Reconnecting…" while a dropped connection is re-established, in place of the stage's words, and its live region announces it. In the chat a View run link sits beside it. The Author's draft on the run view uses the chat's answer prose (`AnswerBody`), chips and tables included. The receipt draws its Audit button only where there is an audit record to open: in the chat, not yet on the run view.

**An answer draws no picture.** Where its markdown has one, a link takes its place, worded "Image: " and the picture's text, in the prose's link style. So the page asks no other host for anything until a person presses it.

**Skeletons:**

- **Shape:** blocks use real line heights and radii, so content replaces them without moving anything.
- **Timing:** they stay still for 300 ms, then show one slow grey sheen at `ambient` speed.
- **Where:** only where the layout is known, never as fake agent output.
- **Spinners:** the six-dot ring replaces every spinner.

## Keyboard

- **A command palette:** Ctrl+K, or ⌘K on Mac.
  - **Sections:** Go to, Actions and Recent.
  - **Search:** it matches titles, case ids, rule ids, clause references and hash prefixes.
  - **Permissions:** results are filtered by role. Approving is never a palette action; it keeps the typed word.
- **Global keys:**
  - `/` searches; `?` opens the shortcut sheet.
  - `g` followed by a letter jumps to a page.
  - `j`/`k` and Enter move through tables; ←/→ move across rail stages.
  - Esc closes the top layer.
- **Dialogs** keep focus inside and return it when they close.
- **A page's first field** takes focus once the page has laid out, as the sign-in card's email does, but not if focus has moved since the field appeared: a route's crossfade can hold that frame back, and the person may already be typing in another field.
- **Every shortcut ignores keys pressed while an input method is composing.**

## Data tables

**An owned `DataTable` for rules, observations and the ledger.**

**Shared behaviour:**

- **Layout:** compact rows, a sticky sunken header, hairline rules and no zebra stripes.
- **Width:** a table wider than its page scrolls sideways in a box of its own and never widens the page. That box is positioned: a label kept for screen readers, such as Actions, is absolute, and would otherwise hang off the page's edge. A long email or name ends in an ellipsis inside its column.
- **Cells:** right-aligned tabular numbers, with units in the header. Identifiers are in Plex Mono. Status is a glyph plus a word.
- **Interaction:** keyboard row navigation. Rows expand inline instead of hiding details in tooltips.
- **Tools:** sorting, filter chips and saved views. Virtualised beyond about 200 rows.

**Each view's columns:**

| View         | Columns                                                                                                       |
| ------------ | ------------------------------------------------------------------------------------------------------------- |
| Rules        | id, parameter, limits with unit and tolerance, clause, pack@version and pack hash, effective date, last fired |
| Observations | subject, parameter, value and unit, rule applied, verdict, link to the evidence page and box                  |
| Ledger       | sequence, time with zone, actor, type, run, input/output hash, previous-hash link, sealed marker              |

**A broken ledger chain** shows as a `stop` row: "entry N was changed after it was written".

## Print

**Receipts, approval records, audit sheets and ledger slices print as records:**

- **Page:** A4 portrait, black on white with 1 px rules. No fills, shadows or animation.
- **The rail** prints as one static line.
- **The full fingerprint** prints in Plex Mono, in groups of four.
- **Header:** the organisation's mark, the classification banner (§7.5) and the document type.
- **Approval block:** who approved, when (with time zone), the fingerprint of what was approved, and the review they were shown (§7.15).
- **Footer:** print time and user, the ledger position, and the QR code (§7.16).

**The layout matches the Word deliverable,** so paper and file agree.

The audit sheet (`/runs/[runId]/audit`) follows these rules: on screen a preview on the sunken ground with one Print button, in print only the sheet. The sheet is paper in either theme, on screen as in print: it takes paper's colour roles, which print gives the whole page, with the light theme's prose ink (`--prose-light`), and its `Logomark` and `StageRail` (with the rail's `NodeGlyph`s) take `paper`, which keeps their light look. Its footer ends with the record's QR code (`QrCode`): the verification page's full address at the record's ledger entry, dark on white in both themes and in print, with a quiet zone of four modules. The receipt shows the same code under its ledger entry, with a link to the page.

## Icons

**Two sources, one family:**

- **Everyday icons are Phosphor** (MIT, `@phosphor-icons/core` 2.1.1).
  - Regular weight on its 256 grid, stroke 16, which is 1 px at 16 px.
  - Bold at 16 px and below.
- **4CE's own concepts get an owned signature set** on the same grid:
  - stroked centrelines with round caps and joins
  - corner radius 8
  - live area 16–240
  - details under about 48 units drawn solid

**The signature set:**

| Glyph                                 | Concept                           | Drawing (256 grid)                                                                                  |
| ------------------------------------- | --------------------------------- | --------------------------------------------------------------------------------------------------- |
| `verdict-pass`                        | Rule verdict PASS                 | The _cell_ (a true pointy-top hexagon, circumradius 105, centred) with Phosphor's check tick inside |
| `verdict-review`                      | REVIEW                            | The cell with a bar and a dot                                                                       |
| `verdict-fail`                        | FAIL                              | The cell with a cross                                                                               |
| `verdict-no-data`                     | NO DATA                           | The cell dashed (six corner chevrons) with a short bar                                              |
| `rule`                                | A rule with cited limits          | A three-zone band with a pointer above the deciding zone                                            |
| `observation` / `-unsure`             | A reading with its box and number | A box with a numbered tab at its corner; dashed when unsure                                         |
| `pack`                                | A signed pack                     | A line-drawn cube at the logo's true 30°                                                            |
| `skill`                               | A skill (guides, never decides)   | A cube body with its lid lifted                                                                     |
| `ledger`                              | The hash chain                    | Three rings on a spine, entry lines, a solid head dot                                               |
| `evidence-pack`                       | The offline-verifiable bundle     | An archive box with a seal ring instead of a slot                                                   |
| `sign-off` / `-pending` / `-returned` | Approval by a named person        | A ring with a tick over a signature line; dashed while pending, a dash when returned                |
| `challenger`                          | The Challenger role               | A tick followed by a question mark                                                                  |
| `unverified`                          | "Could not check"                 | A dashed ring with a question mark                                                                  |

**Roles use Phosphor glyphs:**

| Role       | Icon                    |
| ---------- | ----------------------- |
| Planner    | `path`                  |
| Reader     | `scan`                  |
| Analyst    | `list-magnifying-glass` |
| Author     | `pen-nib`               |
| Challenger | owned `challenger`      |
| Sign-off   | owned `sign-off`        |

**Phosphor also covers:**

| Concept            | Icon                      |
| ------------------ | ------------------------- |
| Subject            | `cube-focus`              |
| Case history       | `clock-counter-clockwise` |
| Calculation        | `math-operations`         |
| Fingerprint        | `fingerprint-simple`      |
| QR                 | `qr-code`                 |
| Deliverables       | `file-*`                  |
| Signature verified | `seal-check`              |
| Sovereignty        | `globe-simple-x`          |
| Knowledge          | `database`                |

**Rules:**

- **The logo:** construction comes from it (true 30° angles, cube spacing, its axes and easing curves), but no glyph contains the logo, its ring of cubes, its star core or its cut-outs.
- **Shapes:**
  - The hexagon _cell_ is only for rule verdicts and the pack and skill cubes. The ring is for run and person state. The cell is never a generic container or a rail node.
  - Dashes always and only mean "not established".
- **Colour:**
  - `currentColor` only; colour comes from a token on the wrapper.
  - Every verdict glyph is paired with its word.
- **Banned Phosphor glyphs:** `cube`, `package`, `hexagon` and `link`, because owned glyphs carry those meanings. `check-circle` and its siblings are never used for rule verdicts.
- **Motion:** only on a state change seen live. It plays once for 120–600 ms, as a stroke drawing in or a move along the logo's axes. The only loop allowed is a slow opacity breathe of at least 2.4 s while something is running. Reduced motion shows the final frame.
- **No glass:** no translucency beyond the flat 0.2 duotone tint. No blur, gradients, highlights, shadows, bevels or shaded cube faces.
- **The registry follows the tables above:** `subject` is `cube-focus` (it was the banned `cube`) and `sovereignty` is `globe-simple-x` (it was `shield-check`). The shell's destinations take them: the subject in the working pack's word (`subject`), Sovereignty (`sovereignty`) and Packs (`pack`).
- **The pack switcher** sits at the top of the open sidebar: the working pack's title and risk tier in `ink-2`, as a menu of one-of choices when more than one pack is active. A switch crossfades the page once (`slow`; 120 ms at most under reduced motion), after the pages' data has reloaded in the new words.
- **The people list** (People's Overview) says under Last Active which time it has: the last activity, or, where only sign-ins are kept, "Signed in 2 hours ago" and "Never signed in", with no green dot for anyone. A refused list or change shows its reason above the table in `stop`.
- **The access roles list** (People's Access roles tab) reads like the pack registry: a list at default density with the person's name in ink and their email in `ink-3`, their access roles in the plan's order, groups, last sign-in as an age, and Locked in `caution`. A person with no role reads as Waiting for approval. Edit roles opens a small dialog of the eight roles as checkboxes; Lock asks first, naming the ledger entry. Both give the person's email, as two people may share a name. The line above the table is `ok` for a saved change, naming its ledger entry when one was written, or for a save that changed nothing, and `stop` for a refusal. Roles show in the working pack's names; in the dialog a renamed role gives the core name as its description.
- **The sign-off panel's gate line** names who approves, on its own line under the panel's header in `gray-600`, with the role in the words of the pack the run was asked under. It turns amber when the signed-in person can't approve (they started the run under maker-checker or gave the first of two approvals), and Approve is disabled. Under an authority rule it names the higher role with the core role behind it, as "This needs a higher role: Approver (Admin).", and a second line gives the rule, the value it judged, the row that matched and the clause; whether the person holds that role is the data source's to check.
- **Saving and signing a version** is one column: the changes with the old value struck through in `stop` and the new in `ok`, the test summary (`stop` with the failing test named, which disables Sign), the new version as a field, and Sign as author as the primary action. Once signed, the version, its short hash and a link to its ledger entry replace the form.
- **The approver's signature** is a small dialog from Pack Studio's home: who signed the version as its author, then the field "Type approve to sign" and Approve, disabled until the word is typed, as the sign-off panel is. The entry written is `ok`; a refusal is `stop`.
- **The rule editor** lists a band rule's bands, each a small form: its limit as a field labelled with the unit and an Apply, then its verdict mark, clause and disposition in `ink-3`; the last band reads "Above the band before". A refused limit is the field's error. The rule's tests sit beside it, as in the workspace.
- **Pack Studio's draft workspace** keeps the tests docked beside the tabs (under them on a narrow page) in an outlined panel: a summary line, `ok` when all pass and `stop` otherwise, then each test with its verdict mark and "Passes" or what it expected and got, in `stop`. The changes against the base version mark the old value `stop` (struck through) and the new one `ok`.
- **The verification page** is one column, for a scanning device: one large result at title size, `ok` with the `signature-verified` glyph for released and unchanged, `stop` for no record, a changed entry or a malformed fingerprint, and `caution` for could not check. Then the fingerprint in full in groups of four with Copy, the ledger entry, the chain, and the release's details as label and value.
- **The evidence-pack export** is a dialog from the receipt's Export evidence pack label (the `evidence-pack` glyph): what the zip holds as label and value, with hashes short, then its classification and size, and one Export. Once exported, the zip's file card and its ledger entry; a denial is `stop`, naming the policy.
- **The ledger** opens with the chain's state: `ok` when intact (with the latest checkpoint), `stop` when broken (an alert), `caution` when it couldn't be checked. The entries are a compact table with hashes short and the previous one linking to the entry before; a sealed entry carries the `signature-verified` glyph, and a broken entry's row is `stop`. A row opens inline to its full hashes in groups of four and its refs. The shell's Ledger destination takes the `ledger` glyph.
- **The approval queue** lists approvals at comfortable density (40 px rows): the run's question as a link, with its subject under it in `ink-3`; the gate role in the words of the pack the run was asked under, whichever pack is working. All, For me to decide and I asked for are a segmented control, as the case list's filter is. With nothing waiting, the page names the roles it checked. The shell's Approvals destination takes the `sign-off` glyph.
- **The collections list** (Knowledge) reads like the pack registry: a list at default density with the `database` glyph by each name, the documents still in ingest after the count in `ink-3`, the last ingest as an age, and the owner. New collection is the one primary action, offered only to an Admin or an owner; it opens a small dialog of a name and a description. The shell's Knowledge destination takes the `database` glyph.
- **The upload area** (a collection) is a dashed box in `line-2` that takes dropped files and firms up while files are over it (an `ink-3` edge on the sunken surface). Upload, the one primary action, opens the file picker; what a collection takes follows in small `ink-3`. With no documents the box holds the empty state, Upload its action. Each file sent becomes a file card in a list that screen readers follow politely.
- **The help under a picker** (the model editor) says in one line what the picker offers ("Approved skills can be selected here."). Where it names another screen, that screen exists: removing one removes its mentions too.
- **The role names** (People's Role names tab): a read-only list at default density, a row per core role and a column per active pack. A pack's own name is in ink; a core name it keeps is in `ink-3`.
- **The sovereignty view, large** (the Sovereignty page): the external connection count with the `sovereignty` glyph at title size, then the canary's result (`ok` when blocked, `stop` when it reached out) and the last sample's time. A count the monitor couldn't take is the dashed "Could not check", never zero. A connector switched on is `caution`, with where it may reach. The facts stay live: a store asks every 3 seconds while anything shows them and the tab is in view, and at once when the tab shows again; the egress pill in each top bar takes its count from it (`LiveEgress`), and the receipt's external-calls label is the compact view, with the `sovereignty` glyph, opening the page.
- **The generator** (`tools/icons`, run as `just icons`) builds every icon component. It rejects any filter, gradient, mask, transform or opacity other than 0.2, and draws a contact sheet at 16, 20, 24 and 32 px next to Phosphor neighbours.
- **Before adoption:** the hexagon verdict badges, the `rule` glyph and the 16 px `skill` glyph are previewed in the real app. Phosphor's circle icons are the fallback for verdicts.

## Checks

- **Design lint** rejects:
  - raw palette classes
  - arbitrary values
  - hex colours outside the token files
  - `backdrop-filter`
  - scaling above 1
- **Contrast test:** every text token on every surface token.
- **axe** on every route.
- **Playwright snapshots** of `/ui` and the pitch-demo screens in light, dark, reduced motion, Hindi and print. The pitch demo's are built, a set of their own outside `just check` (`npm run e2e:snapshots`, macOS's images through Git LFS); `/ui`'s are planned.
