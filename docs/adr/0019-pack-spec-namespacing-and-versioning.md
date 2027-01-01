---
title: "Pack spec: declarative first, signed code, namespacing, versioning"
type: adr
status: planned
owner: R1
updated: 2027-01-01
covers: []
tags: [4ce, adr]
number: 19
decision_status: proposed
superseded_by: null
---

# ADR-0019: Pack spec: declarative first, signed code, namespacing, versioning

## Context

A pack adds one industry or department to 4CE as data: a manifest, rule packs and other files. WP-PK-01 published the schemas of the manifest and the rule pack. WP-PK-02 is the loader, the validator, namespacing and activation with tests (master plan §15, where this record is reserved). A pack comes from outside, what it holds decides verdicts later, and every action writes a [ledger entry](0039-every-action-writes-a-ledger-entry.md). Signing is WP-PK-03 and the rule engine WP-RL-01, neither of them built.

## Decision

Points 13 to 18 are the owner's answers of 2026-12-27 to the six questions of the WP-PK-02 design.

**The spec and the loader**

1. **The loader is in `core/packs`,** below the server. The published JSON Schemas are what a pack is validated against; checks in code say only what a schema can't.
2. **A pack is a folder on the server's disk:** `pack.yaml`, up to three Markdown files beside it and the folders `contents` names, holding data, documents and pictures only. Links, hidden files, other file types and anything over the fixed size limits are refused. There are no settings for the limits.
3. **One strict YAML and JSON reader** for every data file: YAML 1.2's plain scalars, so `yes` and dates are text; no anchors, duplicate keys, other tags, non-finite numbers, lone surrogates or nesting over 32.
4. **Declarative first:** nothing in a pack is imported, evaluated or run. A pack whose `code` list isn't empty is refused until signed code can run (WP-PK-03, WP-SB-01). Every problem of a pack is listed, not only the first.
5. **Every id is `<pack id>/<local id>`** outside its pack, and a rule pack in another pack's namespace is refused. So two packs with the same local ids live side by side.
6. **One SHA-256 names a version's content:** the hash of the sorted lines `<sha256>  <path>`, where `pack.yaml` counts as what it says without `signatures`. Signing a version therefore doesn't change its hash.
7. **Versions are `x.y.z`,** compared as numbers. A dependency's range is comparators separated by spaces, all of which must hold.

**Installing and activating**

8. **Each organisation's versions and their files are kept in the database.** A version's content is never changed or deleted; only signatures may be added to it, and `active` flipped.
9. **The server's operator installs from the command line** (`fource-server packs install`), recorded as the system's. The same content again changes nothing or adds the signatures it brings; another signature for the same role, or other content under the same version, is refused. There is no install route: uploading a bundle is WP-PK-03's.
10. **Activation runs, in order,** these checks under the organisation's lock: the stored files still hash to the version's hash and say what its columns say; every rule pack has an approver; the author's and an approver's signature verify; the tests pass; every dependency is active at a version in range. It acts on what the files say, never on the columns. Retiring is refused while an active pack depends on the pack. Doing what is already done writes nothing.
11. **Two seams fail closed.** The signature verifier is async and takes the activation's database session; the one shipped refuses every pack. Tests are run by one runner for each content kind, and a kind with content and no runner blocks activation.
12. **Reading and changing over the API:** every approved account reads the installed packs; one route activates and retires.

**The owner's answers**

13. **Three ledger types** are approved, with their refs, as in the table below. A change to them needs that approval again. `pack.upgrade` waits until upgrades are built.
14. **Any valid pack installs, signed or not,** and a later copy can add signatures. Activation refuses every pack until WP-PK-03 can check signatures.
15. **A pack with rules, calculators, document kinds or workflows can't activate** until a runner for that kind exists. A test that couldn't run never counts as a pass.
16. **Upgrades are left to Phase 3.** One version of a pack is active at a time; activating another is refused until the first is retired.
17. **An Admin or a Pack Approver** may activate and retire packs.
18. **This record is written in WP-PK-02,** and the rule pack spec with pack signing (ADR-0012) moves to WP-PK-03. JSON Schema is the only schema validation, with no second set of models, and pack files are stored in PostgreSQL, where the master plan names a MinIO bucket for pack bundles.

| Type | Actor | Refs |
| --- | --- | --- |
| `pack.install` | `system`; written again when a later copy adds a signature | `pack`, `pack_version`, `pack_sha256`, `files`, `author_key`, `approver_key` (each key null when that signature is absent; a ref holds text, so it is written empty) |
| `pack.activate` | the user | `pack`, `pack_version`, `pack_sha256`, `author_key`, `approver_key`, `tests` (how many passed) |
| `pack.retire` | the user | `pack`, `pack_version`, `pack_sha256` |

No ref holds a title, a summary or a label, and none of these entries sets an input or output hash.

**Assumed without a question:** the working pack is chosen in the browser, among the server's active packs, with no server state and no entry; and the pack work is stacked on ingest's, so that its migration follows `0011`.

## Alternatives considered

| Option | Why not |
| --- | --- |
| Pydantic models beside the schemas, as the master plan also names | A second copy of a large schema, which would drift |
| Hashing `pack.yaml`'s bytes | Adding the approver's signature would make the same version other content |
| Accepting a `signatures` block as proof until WP-PK-03 | It holds no signature, so a forged one would pass |
| A setting that lets unverified packs activate | A switch that weakens a security rule |
| Activating with tests shown as not run | "Could not check" would read as a pass |
| A small rule runner now | It would repeat WP-RL-01 |
| Pack files in object storage | Installation-wide files need a decision of their own, and packs are small |

## Consequences

- **No pack activates on a real server until WP-PK-03,** and none with rules until WP-RL-01. Installing and reading work.
- **A pack id isn't tied to its author until WP-PK-03,** so another author's higher version of the same id can be installed, and activated once the first is retired.
- **Test results aren't stored:** activation runs the tests each time.
- **The server may update any column of a stored version,** which is why activation compares them with the files.
- **Built in steps,** one branch each; [the pack system](../architecture/packs.md) says what is built.

## Status

Proposed on 2027-01-01 for WP-PK-02, recording what the owner decided on 2026-12-27. To be accepted by R1.
