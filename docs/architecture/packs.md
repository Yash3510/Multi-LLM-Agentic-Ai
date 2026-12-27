---
title: "Pack system"
type: architecture
status: active
owner: R1
updated: 2026-12-28
covers:
  - core/packs/
tags: [4ce, architecture, packs]
---

# Pack system

A pack adds one industry or department to 4CE as data: a manifest, rule packs and other files. The code is [`core/packs`](../../core/packs/README.md). It is WP-PK-02, built one step at a time; so far it publishes the two draft specs (WP-PK-01) and reads one data file strictly. Nothing reads a pack folder yet.

## Public interface

| Name | What it is |
| --- | --- |
| `SCHEMAS`, `schema(name)` | The published JSON Schemas of the pack manifest and the rule pack |
| `load_data(path, data)` | What a `.yaml`, `.yml` or `.json` file of a pack says. `path` picks the parser by its ending, in lower case, and names the file in a refusal; any other ending is refused |
| `MAX_DATA_BYTES` | 1 MiB, the largest data file read |
| `PackUnreadable` | `pack_unreadable` (422). `problems` holds each as `<path>: <problem>`, with the line where PyYAML gives one |

## Reading data files

A pack comes from outside, so its reader refuses what a parser would guess at, expand or fail on. What it gives back holds only text, whole numbers, floats, booleans, nulls, lists and mappings keyed by text.

A byte order mark at the start of a file is ignored in both formats.

**In both formats** a file is refused when it:

- is over 1 MiB, or isn't UTF-8
- holds more than 32 lists and mappings inside one another. A file nested deep enough to exhaust the parser is refused the same way
- repeats a key
- holds NaN, an infinity, or a number too large for a float (`1e999`)
- holds a lone surrogate (U+D800 to U+DFFF) in a key or a value, which the pack's hash, not built yet, could not encode. It was asked for by the pack signing design (WP-PK-03). PyYAML doesn't join an escaped pair such as `"\uD83D\uDE00"`, so that is refused too: write the character itself or `"\U0001F600"`. In JSON a pair is one character

**YAML** is read with PyYAML's pure-Python loader, narrowed:

- Plain scalars resolve as in YAML 1.2's core schema, without its octal and hex, not as in YAML 1.1: `null`, `Null`, `NULL`, `~` and nothing are null; only `true` and `false`, also capitalised or in capitals, are booleans; integers are decimal (`0755` is 755). Everything else is text: `yes`, `no`, `on`, `off`, `1:30`, `1_000`, `0x1F`, and dates and times, so the schemas' text fields such as `signed_at` take them unquoted.
- One document per file. Anchors are refused, so there are no aliases and nothing expands.
- A mapping's keys are text, and `<<` is an ordinary key: there are no merges.
- The only tags built are those for null, booleans, numbers, text, lists and mappings. Any other, a Python tag, a timestamp, binary or a set among them, is refused.

## Not built yet

- WP-PK-02: reading a pack folder, with its file types and size caps; the pack hash; checking the manifest and rule packs against the schemas, and what the schemas can't check; namespacing; the tables, install, the registry, activation and retirement.
- WP-PK-03: signing and verifying.
- The repo check still reads each `pack.yaml` with `yaml.safe_load`, not with this reader.

## Known limits of the design

As WP-PK-02 is designed: no pack activates on a real server until signatures can be checked (WP-PK-03), and none with rules until the rule engine exists (WP-RL-01); test results aren't stored; upgrading an active pack waits for Phase 3; and a pack id isn't tied to its author until WP-PK-03, so another author's higher version of the same id could be installed.

## Decisions

The reading rules will be recorded in ADR-0019, the pack spec, written during WP-PK-02. The rule pack spec and pack signing (ADR-0012) move to WP-PK-03, as the owner decided on 2026-12-27.

## Acceptance

From the master plan: two packs load, validate, activate and run on one core; a pack with a failing test is refused; an unsigned pack is refused; two packs with clashing ids coexist.
