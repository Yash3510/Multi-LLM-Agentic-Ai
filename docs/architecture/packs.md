---
title: "Pack system"
type: architecture
status: active
owner: R1
updated: 2027-01-02
covers:
  - core/packs/
tags: [4ce, architecture, packs]
---

# Pack system

A pack adds one industry or department to 4CE as data: a manifest, rule packs and other files. The code is [`core/packs`](../../core/packs/README.md). It is WP-PK-02, built one step at a time; so far it publishes the two draft specs (WP-PK-01), reads a pack folder safely, computes the pack's hash, checks a pack against the specs and for what the specs can't say, namespaces its ids, has [the tables](#the-tables) for installed versions, [installs](#installing) into them, reads them back for [the registry](#the-registry), [activates](#activating) and [retires](#retiring) a version and lists [the active packs](#the-active-packs). A server's operator installs and lists packs [from the command line](#from-the-command-line), and the API [reads them back and turns them on and off](api.md#packs).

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
| `load_pack(root, caps)` | A folder read and [checked](#checking-a-pack), as a `LoadedPack` |
| `LoadedPack` | `manifest`, `rule_packs` (as parsed, in path order), `files`, `sha256`, and `subjects` and `roles` with [namespaced ids](#namespacing) |
| `qualified(pack_id, local_id)` | [A namespaced id](#namespacing) |
| `manifest_problems(manifest)` | What is wrong with what a `pack.yaml` says, by the schema and [by what it can't say](#what-the-schema-cant-say), each as `<where>: <problem>` |
| `Version` | A version's three numbers, ordered; `Version.parse(text)` reads one |
| `parse_range(text)`, `Range` | [A version range](#versions-and-ranges); `Range.accepts(version)` says whether a version is inside it |
| `PackVersion`, `PackVersionFile` | The rows of [the tables](#the-tables): an installed version and one of its files |
| `install_pack(session, pack, by=)` | [Installs](#installing) a `LoadedPack`, as an `Installed` |
| `Installed` | `version` (the `PackVersion`), `change` (`new`, `signatures` or `none`) and `added` (whose signatures were added) |
| `installed_versions(session)` | Every installed `PackVersion` of the session's organisation, by pack id and then by version number; a row whose `version` column isn't a version comes first, as the oldest |
| `list_packs(session)` | [The registry's](#the-registry) list: a `PackSummary` for each installed pack, by id |
| `pack_detail(session, pack_id)` | [The registry's](#the-registry) reading of one pack, as a `PackDetail` |
| `PackNotFound` | `pack_not_found` (404), no such pack in the organisation. An id that can't be stored (one with a NUL) was never installed, so it gets this too |
| `PackVersionConflict`, `PackSignatureConflict` | `pack_version_conflict` and `pack_signature_conflict` (409), [refusals to install](#installing) |
| `activate_pack(session, pack_id, version=, by=, checks=)` | [Activates](#activating) an installed version, as a `Changed` |
| `Changed` | `version` (the `PackVersion`) and `ledger`, the entry's number or None when nothing was to change |
| `retire_pack(session, pack_id, by=)` | [Retires](#retiring) the active version, as a `Changed` |
| `active_packs(session)` | [The active packs](#the-active-packs) of the organisation, as `ActivePack`s, by id |
| `PackNeededBy` | `pack_needed_by` (409), an active pack depends on the one to retire |
| `read_stored(session, version)` | A `PackVersion` as its stored files say it, as a `StoredPack`. It compares nothing with the row |
| `MAY_ACTIVATE` | The roles that may turn a pack on or off: Admin and Pack Approver |
| `PackChecks` | What activation checks with: a `verifier` and `runners` by content kind, [both refusing by default](#signatures-and-tests) |
| `SignatureVerifier`, `Verified`, `NoVerifier` | The verifier's protocol, the key ids it checked, and the verifier that refuses every pack |
| `TestRunner`, `TestOutcome` | A kind's runner, and one test's `name`, `passed` and `detail` |
| `StoredPack` | `id` (the row's), `pack_id`, `version`, `sha256`, `signatures`, `files`, `manifest` and `rule_packs` |
| `PackVersionNotFound` | `pack_version_not_found` (404), the pack is installed but not that version |
| `PackAltered`, `PackRulesNotApproved`, `PackNotSigned`, `PackTestsCannotRun`, `PackTestsFailed`, `PackNeeds`, `PackVersionActive` | 409, [the refusals to activate](#activating) |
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

`load_pack` reads a folder as above, then checks it:

- what `pack.yaml` says against the pack schema, and then for [what the schema can't say](#what-the-schema-cant-say);
- the rule packs against the rule pack schema, and then [across files](#across-files). The rule packs are the `.yaml`, `.yml` and `.json` files in the folder `contents` names for the rules. Another file there, such as a `README.md`, is stored and not checked;
- every other `.yaml`, `.yml` and `.json` file by reading it, as [above](#reading-data-files). The other folders have no schema yet.

jsonschema skips a `format` unless it is given a check, so the loader brings its own for `date-time`: a date, `T` and a time, in ISO 8601. It asks for neither seconds nor an offset, so it is looser than the RFC 3339 date-time that the format name stands for in JSON Schema: a stricter validator of the published schema may refuse a time that 4CE takes, such as `2026-10-12T10:00`. In a `pattern`, `$` is the end of the text, as JSON Schema reads it; Python's own would also match before a last line break.

Every problem is listed, not only the first, as `<path>: <where>: <problem>`, in one `PackInvalid`. The one exception is that a check beyond a schema waits for its document to pass the schema, so that it never meets a wrong type: the manifest's checks, and those against the manifest's `id` and `kind`, wait for the manifest, and a rule pack's wait for that rule pack. `<where>` is the keys and positions down to the value, joined by `/`, or `manifest` or `rule pack` for the whole document. A rule is one of six shapes, so its problems are those of the shape its `type` names; a rule whose `type` is missing or names none of them is reported as a whole, at the rule. A data file that can't be parsed, a rule pack or not, is `PackUnreadable` and stops the check there.

### What the schema can't say

`manifest_problems` makes these checks of a manifest that passes its schema:

- `code` is empty: nothing can run a pack's code until signing and the sandbox are built (WP-PK-03, WP-SB-01).
- Each role's `core_role` is a role of [`fource.identity.Role`](../../core/identity/README.md).
- No subject id is used twice, and no role id.
- Each dependency's `version` is [a range](#versions-and-ranges), and a pack doesn't depend on itself.
- `id` is at most 64 characters and `version` at most 32, the lengths of the columns that hold them.
- No two kinds in `contents` name the same folder.
- Each signature's `key` is printable text of at most 1000 characters, since [the install entry](#installing) names it in a ledger ref.

The [repo check](repository.md#checks) reads each `packs/<kind>/<id>/pack.yaml` with `load_data` and `manifest_problems`, so what a manifest says passes it only if the loader takes it, and holds `id` and `kind` to the folder's names. It reads no other file of the pack as data and doesn't apply the loader's rules for the folder and its files.

### Across files

`load_pack` also checks what no schema sees:

- A folder at `packs/<kind>/<id>` is named by the manifest's `id` and `kind`, as the repo check asks. A folder anywhere else may have any name.
- Each rule pack's `pack` is `<this pack's id>/<rule pack id>`, so it can't write into another pack's namespace, and its file is `<rule pack id>.yaml`, `.yml` or `.json`. A rule pack id is used once.
- Inside a rule pack, no parameter id and no rule id is used twice; each rule's `parameter`, and each test's `readings` keys, are declared parameters; a `date` rule's `reference` is `run_date` or a parameter; each test's `expect` keys are rule ids; and `effective_from` is a date in the calendar.

A rule pack needn't have `approved_by` to load: activation asks for it.

## Namespacing

Outside its pack every id is `<pack id>/<local id>`: subjects and roles such as `example-sector/record`, and rule packs, which already write it that way. So two packs may both declare `record` and `preparer` without meeting. The ids are computed from the manifest; nothing stores a list of them. A pack id isn't tied to its author yet ([Known limits](#known-limits-of-the-design)).

## Versions and ranges

A version is compared number by number, so `0.10.0` comes after `0.9.0`. A range is comparators with spaces between, all of which must hold, such as `>=0.2 <1.0`. A comparator is `>=`, `>`, `<=`, `<` or `==` with a version of one to three numbers, a missing number being 0; a version alone means `==`. PEP 440 writes its ranges with commas, so these are not its ranges: `>=1.0,<2`, `~1.0` and a space after a sign are refused. So is a tab, a line break or a no-break space: only a space separates comparators.

## The pack hash

One SHA-256 names a version's content. It is the hash of the sorted lines `<sha256>  <path>`, one per file, as `sha256sum` writes them.

- For every file but `pack.yaml`, `<sha256>` is the hash of its bytes.
- For `pack.yaml`, it is the hash of what the file says without `signatures`, as canonical JSON (keys sorted, no spaces, UTF-8). So signing a version doesn't change its hash, and neither does a comment or the layout of `pack.yaml`.

The repository is LF everywhere (`.gitattributes`), so a checkout on Windows hashes like one on Linux.

## The tables

An organisation's installed packs are kept in the database, their files' bytes included, as the owner decided on 2026-12-27. Both tables hold the organisation's id, like every table of one organisation. Their models are in the package and the server's [migration](database.md#migrations) `0012` makes them; [installing](#installing) writes them.

| Table (model) | One row is | It holds |
| --- | --- | --- |
| `pack_versions` (`PackVersion`) | An installed version of a pack | `pack_id`, `version`, the pack hash `sha256`, `kind`, `risk_tier`; `manifest` (what `pack.yaml` says, without `signatures`), `signatures` and `rule_packs` (as parsed, in path order); `file_count`, `size_bytes`; `installed_by` (null for the command line), `install_seq` (the number of the ledger entry that installed it); `active`, `activated_at`, `activated_by` |
| `pack_files` (`PackVersionFile`) | A file of a version | `version_id`, `path` inside the pack, `size`, `sha256` and `content`, its bytes |

The database refuses:

- the same `pack_id` and `version` twice in one organisation
- a second active version of a pack in one organisation
- a `kind` other than `sector` or `cross`, and a `risk_tier` outside 1 to 3
- the same `path` twice in one version

A row is never deleted, because ledger entries name a version by its pack id, version and hash, and past work must still find the content it was checked against. A file is never changed: its bytes are what the hash and the signatures cover. The database holds both: the server's PostgreSQL role has no `DELETE` on either table and no `UPDATE` on `pack_files`, and on SQLite triggers refuse the same.

Of an installed version only signatures may be added, and `active` and its times flipped. The database does not hold this one: the server may update any column of `pack_versions`, so only the code that writes a version keeps it, and [activation compares the columns with the files](#activating).

## Installing

`install_pack(session, pack, by=)` installs a loaded pack in the session's organisation, in the caller's transaction: the version's row, a row for each file with its bytes, and a [`pack.install` entry](ledger.md) whose number the row keeps as `install_seq`. `by` is the user who installs, or None for the server's operator, whose entry has the actor `system`.

Any pack that loads installs, signed or not and with its rule packs approved or not: an installed pack changes nothing until it is [activated](#activating), which asks for both. The owner decided this on 2026-12-27. No signature is verified (WP-PK-03): the `signatures` column holds what the copies said.

What happens when the version (`pack_id` and `version`) is already installed:

| The copy | What happens |
| --- | --- |
| Has the same hash and no new signature | Nothing is written, so an installer can run twice (`change` is `none`) |
| Has the same hash and a signature block the version lacks, such as the approver's | The block joins the `signatures` column and another `pack.install` entry is written (`change` is `signatures`). The files stay as first installed, so the stored `pack.yaml` doesn't show it |
| Has a signature block other than the installed one for the same role | Refused, `pack_signature_conflict`. A block the copy lacks stays |
| Has another hash | Refused, `pack_version_conflict`: a changed pack needs a new version |

`install_pack` takes the organisation's lock first (`lock_org`), so installs at once take turns and the second finds what the first stored. So call it first in its session.

### From the command line

`fource-server packs install <folder>` reads and checks a folder on the server's machine with `load_pack`, before any database is opened, then installs it in the organisation `FOURCE_ORG` as the system. `fource-server packs list` shows what is installed. What both print is under [running the server](api.md#running-it). There is no install route: sending a pack to the server is the signed bundle's work (WP-PK-03).

## The registry

Two reads of the session's organisation, for the web app's pack screens. [`GET /api/packs` and `GET /api/packs/{id}`](api.md#packs) serve them to any approved account. Neither loads a file's bytes: file paths are read, and only for a version that names a `calculators`, `documents` or `workflows` folder.

`list_packs(session)` gives one `PackSummary` for each installed pack, by id. It says what the active version says, or the newest installed when none is active. The server may update the `version` column, so a value that isn't a version doesn't fail a read: its row counts as the pack's oldest.

| Field | What it is |
| --- | --- |
| `id`, `version`, `kind`, `risk_tier`, `active` | The described version's |
| `title`, `summary`, `depends` | From its manifest; each dependency is an `id` and a range |
| `versions_installed` | How many versions of the pack are installed |
| `locale` | The manifest's first locale |
| `subjects`, `roles` | Each with its [namespaced id](#namespacing) and its label in `locale`, or the first label written when it has none in that one. A role also has its `core_role` |
| `signatures` | `author` and `approver`, each a `key` and `signed_at` or None, from the `signatures` column |
| `verified` | False: nothing checks a signature before WP-PK-03 |
| `tests` | `total` and `state` |

`total` counts the tests in the rule packs, the only tests with a format so far. `state` is `none` for a version with no rule pack and no file in a `calculators`, `documents` or `workflows` folder. Otherwise it is `passed` for the active version, since activating it took every test passing, and `not_run` for the rest: no result is stored.

`pack_detail(session, pack_id)` gives the same fields and these, or `PackNotFound` for a pack not installed in the organisation:

- `locales`, `min_profile` (None when the manifest names none) and `sha256`.
- `rule_packs`: each with its `id` (namespaced), `title`, `effective_from`, `approved` (whether it names an `approved_by`), `missing_reading`, `tests` (how many) and `rules`. A rule is its `id` (local to its rule pack), `type`, `parameter` and `clauses`: every clause its outcomes name, each once.
- `versions`, newest first: `version`, `sha256`, `installed_at`, `ledger` (the number of the entry that installed it) and `active`.

## Activating

`activate_pack(session, pack_id, version=, by=, checks=)` turns on an installed version, the newest when `version` is None, for the user `by`. It runs in the caller's transaction under the organisation's lock, so call it first in its session. The user is read again there and must be an active Admin or Pack Approver (`forbidden`), as the owner decided on 2026-12-27. [`PATCH /api/packs/{id}`](api.md#turning-a-pack-on-or-off) calls it, and `retire_pack`, for the web app. The server passes `PackChecks()`, the two refusing seams below, unless `create_app` is given others.

Activating the active version writes nothing (`ledger` is None). One version of a pack is active at a time, so another is refused while one is (`pack_version_active`, "Retire it first"); upgrades wait for Phase 3. Then these checks run, in order, and the first that fails refuses:

| Check | Refusal |
| --- | --- |
| The stored files still hash to the version's hash, and its `pack_id`, `version`, `kind`, `risk_tier`, `manifest` and `rule_packs` columns say what those files say. A stored file that no longer reads is the same refusal, and so is a `version` column that isn't a version, whether it is read to pick the newest or to check an active dependency | `pack_altered` |
| Every rule pack names `approved_by` | `pack_rules_not_approved` |
| The version has the author's and an approver's signature, and the verifier accepts them | `pack_not_signed` |
| Every tested kind has a runner, and every test it runs passes | `pack_tests_cannot_run`, `pack_tests_failed` |
| Each pack in `depends` is active in the organisation at a version in its range. A dependency cycle never activates, since each pack of it waits for another | `pack_needs` |

A refusal writes nothing. Otherwise the version is marked active, with when and by whom, and a [`pack.activate` entry](ledger.md) is written.

**Why the columns are compared.** Signatures cover the files, and the server may update any column of a stored version. So `read_stored` parses `pack.yaml` (without `signatures`, which have their own column) and the rule packs from the stored bytes, activation refuses columns that say anything else, and every later check reads that parsed copy. Equal means the same canonical JSON, so `1` is not `true`. The pack signing design (WP-PK-03) asked for this.

### Signatures and tests

Nothing can check a signature or run a test yet, so activation is handed what does, in `PackChecks`, and both fail closed.

- **The verifier** is `async verify(session, pack)`, and answers with the key ids it checked (`Verified`) or raises `PackNotSigned`. It gets the activation's own session, inside its transaction and after the lock, so that WP-PK-03 can read the trusted keys there and see a key revoked before; it only reads. It is asked only for a version that has both signature blocks. The default, `NoVerifier`, refuses every pack, so **no pack activates on a real server** before WP-PK-03.
- **The runners** are one for each content kind. A version needs the `rules` runner when it has a rule pack, and the `calculators`, `documents` or `workflows` runner when a file sits in that kind's folder. A kind that is needed and has no runner, or whose runner gives no result, is `pack_tests_cannot_run`: a test that couldn't run never counts as a pass. None is shipped: the rule engine (WP-RL-01), calculators (WP-CA-01), evidence reading (WP-RD-01) and workflows (WP-RT-03) bring them. The other kinds don't block. Tests run on every activation and no result is stored.

## Retiring

`retire_pack(session, pack_id, by=)` turns off a pack's active version. The same roles may do it as may activate, under the same lock, so call it first in its session. A pack not installed is `pack_not_found`. A pack with no active version writes nothing (`ledger` is None, and `version` is the one installed last, whatever its number, so no `version` column is read as a number and none can refuse the call).

It is refused while an active pack names this one in `depends` (`pack_needed_by`, "example-sector needs it. Retire that first."), so no active pack is left without what it needs. That is read from the `manifest` column of each active version, which activation matched against its files. The pack being retired is not compared with its stored files: damage to a stored version never keeps it on.

Otherwise the version is marked inactive, its `activated_at` and `activated_by` are cleared (the ledger has them), and a [`pack.retire` entry](ledger.md) is written. A retired version can be activated again, which runs every check and test again. So can another version of the pack, which is how its active version is changed until upgrades are built.

## The active packs

`active_packs(session)` gives the organisation's active packs by id, for the work that will use them, such as the domain model and the rule engine. Each `ActivePack` has `id`, `version`, `sha256`, `manifest` (without `signatures`), `rule_packs`, and `subjects` and `roles` with [namespaced ids](#namespacing). It reads no file: `manifest` and `rule_packs` are the columns, which activation matched against the files, and nothing compares them again afterwards.

## Not built yet

- WP-PK-03: signing and verifying.

## Known limits of the design

As WP-PK-02 is designed: no pack activates on a real server until signatures can be checked (WP-PK-03), and none with rules until the rule engine exists (WP-RL-01); test results aren't stored; upgrading an active pack waits for Phase 3; and a pack id isn't tied to its author until WP-PK-03, so another author's higher version of the same id could be installed, and activated once the installed one is retired. Reading a folder compares the file itself with what the walk saw, not the folders above it: someone who can write in the folder while it is read could swap one for a link at the right instant.

## Decisions

[ADR-0019](../adr/0019-pack-spec-namespacing-and-versioning.md) (proposed) records the pack spec: reading and checking a pack, namespacing, the hash, versions, installing, activating and retiring. The rule pack spec and pack signing (ADR-0012) move to WP-PK-03, as the owner decided on 2026-12-27.

## Acceptance

From the master plan: two packs load, validate, activate and run on one core; a pack with a failing test is refused; an unsigned pack is refused; two packs with clashing ids coexist.
