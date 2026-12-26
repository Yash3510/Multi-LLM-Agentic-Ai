---
title: Map of the knowledge base
type: index
status: active
owner: R1
updated: 2026-12-26
tags: [4ce, index, documentation]
---

# Map of the knowledge base

The knowledge base at a glance: which area answers which question, how the areas link up, and how to read Obsidian's graph. The [index](../README.md) lists every page; this map shows how they fit together.

## Seven areas

```mermaid
flowchart LR
  start["Start<br>map · index · README"]:::start
  now["Now and next<br>state"]:::now
  how["How it works<br>architecture"]:::how
  code["The code<br>package READMEs"]:::code
  why["Why<br>decision records"]:::why
  changed["What changed<br>work log · history · changelog"]:::changed
  rules["How we work<br>rules · glossary · reference"]:::rules
  start --> now & how & why & changed & rules
  why -- decide --> how
  how -- describe --> code
  changed -- records --> how
  changed -- distilled into --> now
  classDef start fill:#C2841A,stroke:#C2841A,color:#111
  classDef now fill:#2E9E6A,stroke:#2E9E6A,color:#111
  classDef how fill:#3D85D8,stroke:#3D85D8,color:#111
  classDef code fill:#D2603A,stroke:#D2603A,color:#111
  classDef why fill:#9A6BD8,stroke:#9A6BD8,color:#111
  classDef changed fill:#7D8896,stroke:#7D8896,color:#111
  classDef rules fill:#23A09B,stroke:#23A09B,color:#111
```

| Area | Answers | Start at |
| --- | --- | --- |
| Start | Where do I begin? | This map, the [index](../README.md) and the [project README](../../README.md) |
| Now and next | What's true right now, and what comes next? | [State](../state.md) |
| How it works | What does 4CE do, and how? | The [architecture overview](../architecture/overview.md), then one page per subsystem in [Architecture](../architecture/README.md) |
| The code | What's in each package? | Each package's `README.md`, linked from the overview's [subsystems table](../architecture/overview.md#subsystems) or from the page that table names |
| Why | Why is it built this way? | [Decision records](../adr/README.md), among them the [model gateway](../adr/0045-model-gateway.md) and [managing accounts](../adr/0048-managing-accounts.md) |
| What changed | What changed, when and why? | The [work log](../log/README.md), one entry per PR; [History](../history/README.md) groups them into milestones and the [changelog](../../CHANGELOG.md) sums up each release |
| How we work | How do we work, and what do the words mean? | [Repository layout and working rules](../architecture/repository.md), [Documentation rules](../architecture/documentation.md), [Licences](../architecture/licences.md), the [glossary](../glossary.md), [AGENTS.md](../../AGENTS.md), [Contributing](../../CONTRIBUTING.md), [Security](../../SECURITY.md), and the reference folders: [Testing](../testing/README.md), [Runbooks](../runbooks/README.md), [Research](../research/README.md), [Packs](../packs/README.md), [Skills](../skills/README.md), [Assurance Reports](../assurance/README.md) and [Templates](../templates/README.md) |

[The canvas](knowledge-base.canvas) lays the same areas out as cards in Obsidian's Canvas. Every card opens its page, and the state page and the two biggest indexes appear live, so it never falls behind them. GitHub shows the file as plain JSON; the table above carries the same links.

## Reading the graph

Open the graph with the graph icon in the left ribbon or Ctrl+G (Cmd+G on a Mac). Every dot is a page and every line a link between two pages. The more links a page has, the bigger its dot, so the indexes are the hubs.

- **Colour is the area,** as in the diagram above.
- **Hover** a dot to light up its links; **click** it to open the page.
- **Focus on one area** by typing in the graph's search box: `path:docs/adr/` shows only the decision records, and `-path:docs/log/` hides the work log.
- **Templates and the canvas are left out:** templates are placeholders, not knowledge, and the canvas links to everything.
- **Folder indexes are all named `README.md`,** so the graph labels them README; hover one to see its folder.

### Colour the graph

Graph settings are per person (see [the vault](../architecture/documentation.md#the-vault)), so set them once: open the graph, then its settings with the gear at the top right.

1. **Filters:** type `-path:docs/templates/ -path:.canvas` in the search box, turn on *Existing files only* and turn off *Orphans*.
2. **Groups:** add one group per row, in this order. A page takes the colour of the first group it matches.

| # | Area | Query | Colour |
| --- | --- | --- | --- |
| 1 | Start | `path:docs/README.md OR path:docs/map/ OR path:/^README\.md$/` | `#C2841A` amber |
| 2 | Now and next | `path:docs/state.md` | `#2E9E6A` green |
| 3 | How we work | `path:docs/architecture/repository.md OR path:docs/architecture/documentation.md OR path:docs/architecture/licences.md` | `#23A09B` teal |
| 4 | Why | `path:docs/adr/` | `#9A6BD8` violet |
| 5 | How it works | `path:docs/architecture/` | `#3D85D8` blue |
| 6 | The code | `path:core/ OR path:apps/` | `#D2603A` vermillion |
| 7 | What changed | `path:docs/log/ OR path:docs/history/ OR path:CHANGELOG.md` | `#7D8896` slate |
| 8 | How we work | `path:docs/ OR file:AGENTS OR file:CONTRIBUTING OR file:SECURITY` | `#23A09B` teal |

3. **Display:** turn off *Arrows*, then set *Text fade threshold* to -0.6, *Node size* to 1.25 and *Link thickness* to 0.6. Names stay hidden until you zoom in, so the colours carry the overview.
4. **Forces:** set *Centre force* to 0.6, *Repel force* to 15, *Link force* to 0.6 and *Link distance* to 120. The areas then settle into loose clusters instead of one knot.

To set the sliders by eye, aim at these points along each one, in the order above: about 40%, 25% and 10%, then 60%, 75%, 60% and 20%.
