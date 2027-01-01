# fource-packs

The pack system: how a pack declares itself and how it authors rules. Today it publishes the two draft specs (WP-PK-01), reads a pack folder safely, computes the pack's hash, checks a pack against the specs and for what the specs can't say, namespaces its ids, models the tables of installed versions, installs into them, reads them for the registry, which the server's API serves, activates and retires a version, and lists the active packs; signing follows in WP-PK-03. [The pack system](../../docs/architecture/packs.md) says what each step does.

**Owner:** R1

## Public API

| Name | What it is |
| --- | --- |
| `SCHEMAS` | The schema names: `pack` and `rule-pack` |
| `schema(name)` | The JSON Schema (draft 2020-12) for a pack manifest (`pack.yaml`) or a rule pack |
| `load_data(path, data)` | What a `.yaml`, `.yml` or `.json` file of a pack says, [read strictly](../../docs/architecture/packs.md#reading-data-files) |
| `MAX_DATA_BYTES` | 1 MiB, the largest data file read |
| `read_folder(root, caps)` | The manifest and every `PackFile` of a pack folder, [read safely](../../docs/architecture/packs.md#reading-a-pack-folder) |
| `PackFile` | One file of a pack: `path` inside the pack with `/`, `data` (its bytes) and `sha256` |
| `Caps` | The most a folder may hold, with the defaults |
| `pack_sha256(manifest, files)` | [The pack hash](../../docs/architecture/packs.md#the-pack-hash), which signatures don't change |
| `PackVersion`, `PackVersionFile` | The rows of [the tables](../../docs/architecture/packs.md#the-tables): an installed version and one of its files |
| `install_pack(session, pack, by=)` | [Installs](../../docs/architecture/packs.md#installing) a `LoadedPack` in the session's organisation, with its files and its ledger entry |
| `Installed` | What `install_pack` gives: `version`, `change` (`new`, `signatures` or `none`) and `added` |
| `installed_versions(session)` | Every installed `PackVersion` of the organisation, by pack id and then by version number; a row whose `version` column isn't a version comes first, as the oldest |
| `list_packs(session)` | [The registry's](../../docs/architecture/packs.md#the-registry) list, a `PackSummary` for each installed pack |
| `pack_detail(session, pack_id)` | One pack in full, as a `PackDetail` |
| `activate_pack(session, pack_id, version=, by=, checks=)` | [Activates](../../docs/architecture/packs.md#activating) an installed version, as a `Changed` |
| `Changed` | `version` (the `PackVersion`) and `ledger` (None when nothing was to change) |
| `retire_pack(session, pack_id, by=)` | [Retires](../../docs/architecture/packs.md#retiring) the active version, as a `Changed` |
| `active_packs(session)` | [The active packs](../../docs/architecture/packs.md#the-active-packs), as `ActivePack`s, without any file |
| `PackNeededBy` | An active pack depends on the one to retire (`pack_needed_by`) |
| `read_stored(session, version)` | A version as its stored files say it, as a `StoredPack` |
| `MAY_ACTIVATE` | The roles that may turn a pack on or off |
| `PackChecks` | The signature `verifier` and the test `runners`, [both refusing by default](../../docs/architecture/packs.md#signatures-and-tests) |
| `SignatureVerifier`, `Verified`, `NoVerifier` | The verifier's protocol, its answer, and the one that refuses every pack |
| `TestRunner`, `TestOutcome` | A kind's test runner and one test's outcome |
| `PackNotFound` | No such pack in the organisation (`pack_not_found`) |
| `PackVersionNotFound` | Not that version of the pack (`pack_version_not_found`) |
| `PackAltered`, `PackRulesNotApproved`, `PackNotSigned` | Stored files or columns changed since the install, a rule pack with no approver, signatures missing or not checkable |
| `PackTestsCannotRun`, `PackTestsFailed` | Tests that nothing can run, and tests that fail |
| `PackNeeds`, `PackVersionActive` | A dependency not active in range, and another version already active |
| `PackVersionConflict` | The version is installed with other content (`pack_version_conflict`) |
| `PackSignatureConflict` | The version is installed with another signature for the same role (`pack_signature_conflict`) |
| `PackUnreadable` | A folder or file that was refused (`pack_unreadable`), with each problem in `problems` |
| `load_pack(root, caps)` | A folder read and [checked](../../docs/architecture/packs.md#checking-a-pack) |
| `LoadedPack` | What `load_pack` gives: `manifest`, `rule_packs`, `files`, `sha256`, and `subjects` and `roles` with namespaced ids |
| `qualified(pack_id, local_id)` | [A namespaced id](../../docs/architecture/packs.md#namespacing), `<pack id>/<local id>` |
| `manifest_problems(manifest)` | What is wrong with what a `pack.yaml` says, by the schema and [by what it can't say](../../docs/architecture/packs.md#what-the-schema-cant-say); the repo check uses it too |
| `Version` | A version's three numbers, ordered; `Version.parse(text)` reads one |
| `parse_range(text)`, `Range` | [A version range](../../docs/architecture/packs.md#versions-and-ranges) such as `>=0.2 <1.0`; `Range.accepts(version)` |
| `PackInvalid` | A pack that breaks the specs (`pack_invalid`), with each problem in `problems` |

```python
from pathlib import Path
from fource.packs import load_pack

pack = load_pack(Path("path/to/a-pack"))
```

## The specs (draft 1)

- **Pack manifest** ([`pack.schema.json`](src/fource/packs/schemas/pack.schema.json)): id, title, semantic version, kind (`sector` or `cross`), risk tier, summary, locales, dependencies with version ranges, minimum profile, subjects and roles with per-locale labels, the content folders it ships, signed code, and signatures. Signatures may be absent while authoring; activation requires them.
- **Rule Pack** ([`rule-pack.schema.json`](src/fource/packs/schemas/rule-pack.schema.json)): the rulebook it cites (clause references and limits, never its text), author, approver, effective date, parameters with units, rules, the verdict for a missing reading (never `PASS`), and tests (at least one). Rule types: `band`, `enum`, `presence` / `absence`, `expression`, `date` and `authority`, each with an exact shape; every outcome names its clause.

Decided in [ADR-0019](../../docs/adr/0019-pack-spec-namespacing-and-versioning.md) (proposed) and ADR-0012 (to be written with WP-PK-03, the signing work). Open points are listed in [the work log](../../docs/log/README.md).

## Tests

```
uv run pytest core/packs
```
