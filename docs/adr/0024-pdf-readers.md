---
title: "PDF readers"
type: adr
status: planned
owner: R1
updated: 2026-12-27
covers: []
tags: [4ce, adr]
number: 24
decision_status: accepted
superseded_by: null
---

# ADR-0024: PDF readers

## Context

Ingest ([ADR-0049](0049-ingest-and-malware-scanning.md)) has to read PDFs: the text with where it stands on each page, and later a picture of each page that holds none. PDF libraries are large C and C++ code reading untrusted files. The project lead asked on 2026-12-26 for two readers that can stand in for each other, pypdfium2 and PyMuPDF, and ruled out buying PyMuPDF's commercial licence. This number was reserved by the master plan (§15) for PyMuPDF under that licence.

## Decision

1. **Two readers, one contract.** Each runs as a child process: a JSON request on stdin, and in the answer pages of positioned text and sizes, with a PNG of a page when rendering (`pdf-pages.schema.json`, beside the package's code). `FOURCE_KNOWLEDGE_PDF_READER` chooses one, pypdfium2 by default. The other, where it is set up, is tried when the first can't read a file, within what is left of the one deadline. A timeout or a page limit tries no other, so a hostile file can't take twice the time.
2. **pypdfium2** (PDFium) is a dependency of `fource-knowledge`.
3. **PyMuPDF is used under AGPL-3.0,** with no commercial licence, and only in `deploy/pdf-helper/`: a program of 4CE's own, licensed AGPL-3.0-or-later, with its own lock, outside the uv workspace and run as a child process. Its source, licence and notices ship with it. Nothing in `core/`, `apps/` or `packs/` imports it. The program is `pyproject.toml`, `uv.lock`, `LICENSE`, `NOTICE`, `SOURCE`, `README.md`, `src/pdf_helper/__init__.py` and its tests in `tests/`; `just pdf-helper` installs it and `just pdf-helper-test` tests it, neither part of `just check`.
4. **The licence gate and the import scan have no commercial exception,** and refuse PyMuPDF anywhere in the workspace. They changed with the step that built the helper.
5. **The licences bundled in pypdfium2 are approved.** The project lead approved them on 2026-12-27 for pypdfium2 5.16.1, with the credit notices they require ([`core/knowledge/NOTICE`](../../core/knowledge/NOTICE)). Those the policy doesn't name are the FreeType License, the IJG licence, libpng-2.0, the libtiff licence, HarfBuzz's "Old MIT" licence, the Anti-Grain Geometry 2.3 notice and Apache-2.0 with the LLVM exception (one library also offers the Boost licence). The rest are Apache-2.0, BSD, CC-BY-4.0 (documentation), MIT, Unicode and Zlib. [`tools/licence-review.toml`](../../tools/licence-review.toml) holds the whole expression, pinned to that version, so an update is read again.
6. **4CE ships no musl build of pypdfium2.** The musl wheels also carry libgcc and libstdc++, under GPL-3.0 with the GCC Runtime Library Exception 3.1. They are not in the approved expression, so shipping 4CE on a musl system (such as Alpine) needs a new decision.

## Alternatives considered

| Option | Why not |
| --- | --- |
| PyMuPDF's commercial licence | Declined by the project lead |
| PyMuPDF inside the workspace | It would import AGPL code into 4CE ([ADR-0023](0023-third-party-services.md) point 2) |
| pypdfium2 alone | Two interchangeable readers were asked for |
| PyMuPDF alone, without pypdfium2's bundled licences | The same, and the AGPL program would be the only reader |
| The helper as a container service | Possible later; heavier for one function |

## Consequences

- **The master plan changes.** This replaces the title reserved here and the plan's parts that buy a PyMuPDF licence. It also amends Appendix A's Denied row (and [licences](../architecture/licences.md)) to allow this one AGPL import, [ADR-0023](0023-third-party-services.md) points 1 and 2 (the helper is neither an upstream service nor in the workspace), [ADR-0015](0015-licence-allowlist-and-sbom-gate.md) point 3 and the matching rule in `AGENTS.md`.
- **The legal review** of [ADR-0023](0023-third-party-services.md) point 5 also covers whether a child process exchanging this JSON keeps 4CE a separate program, which is why the contract stays narrow.
- **Buyers receive the helper's source.**
- **The gate doesn't see the helper's lock,** so a new PyMuPDF or a new package there is read by a person.
- **What is in each binary is unverified.** The licences are those of the files pypdfium2 ships, read on 2026-12-27. Its V8 and Android files were left out: the wheel read is built without V8, and 4CE ships no Android build. ICU's licence file also names build scripts of ICU's own under GPL with the Autoconf exception, and LLVM's reprints its older NCSA licence; neither is code in the library, and neither is in the expression.

## Status

Accepted by R4 on 2026-12-26, point 4 being a change to the licence policy, and marked accepted with the step that built the helper. Points 5 and 6 carry the project lead's approval of 2026-12-27.
