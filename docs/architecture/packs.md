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

A pack adds one industry or department to 4CE as data: a manifest, rule packs and other files. The code is [`core/packs`](../../core/packs/README.md). It is WP-PK-02, built one step at a time; so far it publishes the two draft specs (WP-PK-01), reads a pack folder safely, computes the pack's hash and checks a pack against the specs. What the specs can't express isn't checked yet, and nothing installs a pack.

## Public interface

| Name | What it is |
| --- | --- |
| `SCHEMAS`, `schema(name)` | The published JSON Schemas of the pack manifest and the rule pack |
| `load_data(path, data)` | What a `.yaml`, `.yml` or `.json` file of a pack says. `path` picks the parser by its ending, in lower case, and names the file in a refusal; any other ending is refused |
| `MAX_DATA_BYTES` | 1 MiB, the largest data file read |
| `read_folder(root, caps)` | What `pack.yaml` says, and every file of the folder as a `PackFile`, in path order |
| `PackFile` | `path` inside the pack with `/`, `data` (its bytes) and `sha256` |
| `Caps` | The most a folder may hold; the defaults are under [Reading a pack folder](#reading-a-pack-folder) |
| `pack_sha256(manifest, files)` | [The pack hash](#the-pack-hash) |
| `load_pack(root, caps)` | A folder read and [checked against the specs](#checking-a-pack), as a `LoadedPack` |
| `LoadedPack` | `manifest`, `rule_packs` (as parsed, in path order), `files` and `sha256` |
| `manifest_problems(manifest)` | What is wrong with what a `pack.yaml` says, each as `<where>: <problem>` |
| `FORMATS` | The `date-time` check for the schemas, for any validator of them |
| `PackUnreadable` | `pack_unreadable` (422). `problems` holds each as `<path>: <problem>`, with the line where PyYAML gives one |
| `PackInvalid` | `pack_invalid` (422). `problems` holds every one as `<path>: <where>: <problem>` |

## Reading data files

A pack comes from outside, so its reader refuses what a parser would guess at, expand or fail on. What it gives back holds only text, whole numbers, floats, booleans, nulls, lists and mappings keyed by text.

A byte order mark at the start of a file is ignored in both formats.

**In both formats** a file is refused when it:

- is over 1 MiB, or isn't UTF-8
- holds more than 32 lists and mappings inside one another. A file nested deep enough to exhaust the parser is refused the same way
- repeats a key
- holds NaN, an infinity, or a number too large for a float (`1e999`)
- holds a lone surrogate (U+D800 to U+DFFF) in a key or a value, which [the pack hash](#the-pack-hash) could not encode. It was asked for by the pack signing design (WP-PK-03). PyYAML doesn't join an escaped pair such as `"\uD83D\uDE00"`, so that is refused too: write the character itself or `"\U0001F600"`. In JSON a pair is one character

**YAML** is read with PyYAML's pure-Python loader, narrowed:

- Plain scalars resolve as in YAML 1.2's core schema, without its octal and hex, not as in YAML 1.1: `null`, `Null`, `NULL`, `~` and nothing are null; only `true` and `false`, also capitalised or in capitals, are booleans; integers are decimal (`0755` is 755). Everything else is text: `yes`, `no`, `on`, `off`, `1:30`, `1_000`, `0x1F`, and dates and times, so the schemas' text fields such as `signed_at` take them unquoted.
- One document per file. Anchors are refused, so there are no aliases and nothing expands.
- A mapping's keys are text, and `<<` is an ordinary key: there are no merges.
- The only tags built are those for null, booleans, numbers, text, lists and mappings. Any other, a Python tag, a timestamp, binary or a set among them, is refused.

## Reading a pack folder

`read_folder` takes a folder on the server's disk. It stops at the first thing it refuses, naming the path.

**What a pack holds**

- At the top: `pack.yaml` (required), `README.md`, `CHANGELOG.md` and `AGENTS.md`, and the folders `contents` names. A folder named there may be missing, which means it is empty: git keeps no empty folders.
- A kind's folder is whatever `contents` gives it, so `rules: my-rules/` is where the rules are. The rules folder holds no folders.
- Inside the folders: `.yaml`, `.yml`, `.json`, `.md`, `.txt`, `.csv`, `.pdf`, `.png`, `.jpg`, `.jpeg`, `.docx`, `.xlsx` and `.pptx` files. Nothing else, so a pack carries no script.
- A name is letters, digits, `-` and `_`, starting with a letter or digit, with one ending at most, in lower case. So there is no hidden file, space or `..`. Two names in a folder that differ only in case are refused, so a pack reads the same on every system.
- A Git LFS pointer is refused, saying to run `git lfs pull`: it is not the file, and its hash would not be the file's.

Of `contents`, reading needs only that it maps each kind to text; the rest is [checked against the schema](#checking-a-pack).

**The most a folder may hold** (`Caps`; there are no settings): 1000 files, 8 MiB a file, 32 MiB a pack, folders 6 deep and 200 characters a path inside the pack. A data file that is parsed is at most 1 MiB, so `pack.yaml` is too.

**Safety.** Nothing in a pack is imported, evaluated or run.

- Names come only from listing the folder, never from the manifest.
- Symbolic links, Windows junctions and anything but plain files and folders are refused, and each path, resolved, must be inside the pack.
- Each file is opened without following a link, where the system can do that. What is open must be a regular file with the same device and inode the walk saw, and at most one byte past the cap is read from it.
- Each file is read once. That copy is what is hashed, parsed and, later, stored.

## Checking a pack

`load_pack` reads a folder as above, then checks it against the two published schemas:

- what `pack.yaml` says against the pack schema;
- each `.yaml`, `.yml` and `.json` file under `rules/` against the rule pack schema. Only a folder named `rules/` is searched so far: rule packs in another folder that `contents` names for the rules aren't checked yet.

jsonschema skips a `format` unless it is given a check, so `FORMATS` checks `date-time`: a date, `T` and a time, in ISO 8601. It asks for neither seconds nor an offset, so it is looser than the RFC 3339 date-time that the format name stands for in JSON Schema: a stricter validator of the published schema may refuse a time that 4CE takes, such as `2026-10-12T10:00`. In a `pattern`, `$` is the end of the text, as JSON Schema reads it; Python's own would also match before a last line break.

Every problem is listed, not only the first, as `<path>: <where>: <problem>`, in one `PackInvalid`. `<where>` is the keys and positions down to the value, joined by `/`, or `manifest` or `rule pack` for the whole document. A rule is one of six shapes, so its problems are those of the shape its `type` names; a rule whose `type` is missing or names none of them is reported as a whole, at the rule. A rule pack that can't be parsed is `PackUnreadable`, like any data file, and stops the check there.

## The pack hash

One SHA-256 names a version's content. It is the hash of the sorted lines `<sha256>  <path>`, one per file, as `sha256sum` writes them.

- For every file but `pack.yaml`, `<sha256>` is the hash of its bytes.
- For `pack.yaml`, it is the hash of what the file says without `signatures`, as canonical JSON (keys sorted, no spaces, UTF-8). So signing a version doesn't change its hash, and neither does a comment or the layout of `pack.yaml`.

The repository is LF everywhere (`.gitattributes`), so a checkout on Windows hashes like one on Linux.

## Not built yet

- WP-PK-02: what the schemas can't check, in the manifest, the rule packs and the other data files; namespacing; the tables, install, the registry, activation and retirement.
- WP-PK-03: signing and verifying.
- The repo check still reads each `pack.yaml` with `yaml.safe_load` and a validator of its own, so it can accept a manifest `load_pack` refuses.

## Known limits of the design

As WP-PK-02 is designed: no pack activates on a real server until signatures can be checked (WP-PK-03), and none with rules until the rule engine exists (WP-RL-01); test results aren't stored; upgrading an active pack waits for Phase 3; and a pack id isn't tied to its author until WP-PK-03, so another author's higher version of the same id could be installed. Reading a folder compares the file itself with what the walk saw, not the folders above it: someone who can write in the folder while it is read could swap one for a link at the right instant.

## Decisions

The reading rules will be recorded in ADR-0019, the pack spec, written during WP-PK-02. The rule pack spec and pack signing (ADR-0012) move to WP-PK-03, as the owner decided on 2026-12-27.

## Acceptance

From the master plan: two packs load, validate, activate and run on one core; a pack with a failing test is refused; an unsigned pack is refused; two packs with clashing ids coexist.
