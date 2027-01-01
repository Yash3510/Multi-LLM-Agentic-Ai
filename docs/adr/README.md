---
title: Architecture decision records
type: index
status: active
owner: R1
updated: 2026-12-25
covers:
  - docs/adr/
tags: [4ce, adr]
---

# Architecture decision records

One record per decision, named `NNNN-kebab-title.md`. Once a record is accepted it is never edited, except to set `superseded_by`; a changed decision gets a new record (master plan §6.6).

Numbers 0009 to 0034 are reserved by the master plan (§15) for the decisions it lists. ADR-0001 to 0008 live in the archived fork; 0002 to 0008 are carried over when the code they govern is ported.

| ADR                                                 | Title                                                 | Decision status |
| --------------------------------------------------- | ----------------------------------------------------- | --------------- |
| [0009](0009-own-core-and-clean-room.md)             | Own core and clean room                               | proposed        |
| [0010](0010-modular-monolith-on-one-database.md)    | A modular monolith on one database                    | proposed        |
| [0014](0014-ledger-with-signed-checkpoints.md)      | Ledger with signed checkpoints                        | proposed        |
| [0015](0015-licence-allowlist-and-sbom-gate.md)     | Licence allowlist and SBOM gate                       | proposed        |
| [0018](0018-sector-neutral-core.md)                 | A sector-neutral core; industries as packs            | proposed        |
| [0019](0019-pack-spec-namespacing-and-versioning.md) | Pack spec: declarative first, signed code, namespacing, versioning | proposed |
| [0023](0023-third-party-services.md)                | Third-party services: unmodified, separate, with source | proposed      |
| [0024](0024-pdf-readers.md)                          | PDF readers                                           | accepted 2026-12-26 |
| [0026](0026-redis-for-live-state.md) | Redis for live events, cache, locks and rate limits | proposed |
| [0029](0029-repository-layout-and-working-rules.md) | Repository layout and working rules                   | proposed        |
| [0031](0031-documentation-knowledge-base.md)        | Documentation as the project's knowledge base         | proposed        |
| [0032](0032-agent-instructions.md)                  | Agent instructions                                    | proposed        |
| [0035](0035-frontend-foundations.md)                | Frontend foundations                                  | proposed        |
| [0036](0036-mpl-build-tools-and-licence-mapping.md) | MPL-2.0 build and test tools, and the licence mapping | proposed        |
| [0037](0037-licence-approvals-for-the-backend-stack.md) | Licence approvals for the backend stack | proposed |
| [0038](0038-signed-tokens-for-sign-in.md) | Signed tokens for sign-in | proposed |
| [0039](0039-every-action-writes-a-ledger-entry.md) | Every action writes a ledger entry | proposed |
| [0040](0040-job-queue-on-postgresql.md) | Job queue on PostgreSQL | proposed |
| [0041](0041-exact-match-look.md) | Exact-match look | proposed |
| [0042](0042-motion-language.md) | Motion language | proposed |
| [0043](0043-soft-glass-surfaces.md) | Soft glass surfaces | proposed |
| [0044](0044-file-storage-behind-one-interface.md) | File storage behind one interface | proposed |
| [0045](0045-model-gateway.md) | Model gateway | proposed |
| [0046](0046-connect-screens-to-the-server-one-at-a-time.md) | Connect screens to the server one at a time | proposed; amended 2026-11-25 (WP-UI-05 in two parts) |
| [0047](0047-ignore-one-gitleaks-finding-on-stand-in-data.md) | Ignore one gitleaks finding on stand-in data | accepted 2026-12-08 |
| [0048](0048-managing-accounts.md) | Managing accounts | proposed; amended 2026-12-24 (the owner's word on sign-up) and 2026-12-25 (after review: what nobody has approved yet, and wording; point 1: the sign-up switch in a settings table of its own, migration `0009`) |
| [0049](0049-ingest-and-malware-scanning.md) | Ingest and malware scanning | accepted 2026-12-26 |
| [0050](0050-licences-inside-lxml-and-pillow.md) | Licences inside the lxml and Pillow wheels | accepted 2026-12-27 |
| [0051](0051-chats-and-runs-first-as-direct-answers.md) | Chats and runs, first as direct answers | proposed |
