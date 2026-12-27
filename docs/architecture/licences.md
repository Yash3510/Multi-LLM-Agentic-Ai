---
title: Licences and the licence gate
type: architecture
status: active
owner: R4
updated: 2026-11-22
covers:
  - tools/licence_gate.py
  - tools/import_scan.py
  - tools/sbom.py
  - tools/licence-review.toml
tags: [4ce, architecture, licences]
---

# Licences and the licence gate

4CE owns its code and ships nothing it can't legally ship. Every build generates an SBOM and fails on any dependency the policy doesn't allow. `just licences` runs all four steps, and `just check` includes it.

## The policy

Master plan Appendix A, as amended by ADR-0049 and ADR-0024. Changing it is R4's decision, recorded in an ADR; it is never changed to get a build green.

| Class | Licences | Rule |
| --- | --- | --- |
| Allowed anywhere | MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, PostgreSQL, PSF-2.0, Zlib, HPND, Unicode, OFL-1.1 (fonts), CC0-1.0, CC-BY-4.0 (data, with attribution) | Use freely, through our interfaces |
| Allowed as an unmodified separate service | AGPL-3.0, including Redis's AGPL option; GPL-2.0-only for ClamAV ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)) | Never imported into 4CE code and never modified. Licence, notices and source ship with every image and update. |
| Allowed only in a separate program of 4CE's own | AGPL-3.0, for PyMuPDF alone | Only in `deploy/pdf-helper/`, licensed AGPL-3.0-or-later, outside the uv workspace and run as a child process. No commercial licence. Its licence, notices and source ship with it ([ADR-0024](../adr/0024-pdf-readers.md)). |
| Review required | MPL-2.0, LGPL-2.1/3.0, EPL-2.0; vendor redistributable runtimes | Only unmodified, as a separate process or dynamic link, and only after an ADR |
| Denied | SSPL, RSAL, BSL, Commons Clause, Elastic License; AGPL or GPL code imported into 4CE's own code, except PyMuPDF as the row above says; non-commercial licences | Never shipped |

## How the gate works

1. **SBOM.** [`tools/sbom.py`](../../tools/sbom.py) writes the CycloneDX SBOM of the synced Python environment to `build/sbom/python.cdx.json`, using `cyclonedx-bom` 7.5.0 through `uvx`. The SBOM is generated, never committed.
2. **Licence gate.** [`tools/licence_gate.py`](../../tools/licence_gate.py) reads the SBOM and fails on any component whose licence isn't allowed anywhere:
   - **Expressions are strict.** Every licence in an `AND` or `OR` expression must be allowed. Electing one option of an `OR` is proposed in [ADR-0036](../adr/0036-mpl-build-tools-and-licence-mapping.md) and waits on R4.
   - **Unclear metadata is read by a person.** Some packages only say "BSD License". Someone reads the package's LICENSE file and records the licence in [`tools/licence-review.toml`](../../tools/licence-review.toml), pinned to that version, so an update is read again.
   - **Approvals by ADR.** A review-required licence passes only for a package an ADR approved: `[[approved]]` in `tools/licence-review.toml` names the package, its exact licence and the ADR ([ADR-0037](../adr/0037-licence-approvals-for-the-backend-stack.md) approves psycopg, psycopg-binary, certifi, cffi and, for the CA list it bundles, botocore). A changed licence lapses the approval.
   - **4CE's own packages** (`fource-*`) are skipped. No other package is: PyMuPDF in the workspace fails like any AGPL library.
3. **Import scan.** [`tools/import_scan.py`](../../tools/import_scan.py) parses every import in `core/`, `apps/` and `packs/`, finds the package that provides it, and fails if that package's licence is denied, or if the SBOM gives it none (PyMuPDF's own metadata names none). It doesn't read `deploy/`, where the PDF helper is a separate program. An import that no installed package provides also fails.

4. **Third-party bundle.** `tools/licence_gate.py --bundle` checks that every bundled service ships its licence, notices, exact version and source; see [bundled services](services.md#the-third-party-bundle).

**Scope today:** the Python environment, including development tools, and the bundled services. `apps/web` is on `4ce-core`, but its npm packages aren't checked yet: reading the npm SBOM waits on ADR-0036 ([frontend](frontend.md)).

## Measured

On 2026-10-12, at commit `99ccbf9`, on Linux: `just licences` checked 30 components and scanned 6 files with no problems. On Windows (CI) the environment also holds `colorama`, whose metadata only says "BSD License"; its LICENSE.txt was read and recorded as BSD-3-Clause. Without `licence-review.toml`, exactly the packages it lists fail.

On 2026-10-17, with `apps/server` and its dependencies installed on Linux, `just licences` checked 52 components and scanned 27 files with no problems. `uvloop` (pulled in by `uvicorn[standard]` on Linux and macOS) says only "Apache Software License" and "MIT License" as classifiers; its two LICENSE files were read and it is recorded as `MIT OR Apache-2.0`, both options allowed anywhere.

Later on 2026-10-17, with `httpx` added for the API tests, `just licences` checked 62 components and scanned 47 files with no problems. `httpx` names BSD-3-Clause in its metadata and again the classifier "BSD License", which the gate cannot match; its LICENSE.md was read and recorded as BSD-3-Clause. `certifi` (the certificate bundle `httpx` loads, approved by ADR-0037 as MPL-2.0) names MPL-2.0 twice in its metadata, once as an SPDX id and once as a classifier text the gate cannot match, and an approval needs a single value; its LICENSE file (the MPL 2.0 notice) was read and recorded as MPL-2.0, so the approval holds.

**Sign-in and ledger dependencies.** `pyjwt[crypto]` (the token library of [identity](identity.md#tokens)) pulls in `cryptography`; the extra is kept because pyright's strict mode needs it. `cryptography` 50.0.2 declares `Apache-2.0 OR BSD-3-Clause` in its installed metadata (`License-Expression`; its `dist-info/licenses` folder holds LICENSE, LICENSE.APACHE and LICENSE.BSD). Both options are allowed anywhere, so the strict gate passes it with no entry in `licence-review.toml`. `fource-ledger` depends on `cryptography` directly, for Ed25519 checkpoints ([ledger](ledger.md)); same version and licence, no new component.

On 2026-10-25, at commit `88c1cfa`, on Linux, with the ledger added, `just licences` checked 63 components and scanned 67 files with no problems, and checked the 5 bundled services.

**Queue and live-state dependencies.** `redis` 8.1.0 (redis-py, the client of the bundled Redis) declares `License-Expression: MIT` and has no runtime dependencies on Python 3.12; it is imported only in `core/live`. `fource-jobs` now depends on `psycopg` directly (for LISTEN), approved by [ADR-0037](../adr/0037-licence-approvals-for-the-backend-stack.md). fakeredis was not added (BSD-3-Clause, but it would bring sortedcontainers, whose metadata says only "Apache 2.0"; [ADR-0026](../adr/0026-redis-for-live-state.md)).

On 2026-10-31, at commit `aab1c6c`, on Linux, with the queue and the live store added, `just licences` checked 66 components and scanned 93 files with no problems, and checked the 5 bundled services.

**Storage dependencies.** `fource-storage` ([file storage](storage.md)) depends on boto3 and urllib3 directly. Installed with them, at the locked versions:

| Package | Version | Licence | Role |
| --- | --- | --- | --- |
| boto3, botocore, s3transfer | 1.44.5, 1.44.5, 0.19.3 | Apache-2.0 | The S3 client, imported only in `core/storage` |
| jmespath, six, urllib3 | 1.1.0, 1.17.0, 2.8.0 | MIT | botocore's runtime dependencies |
| python-dateutil | 2.9.0.post0 | Apache-2.0 and BSD-3-Clause | botocore's runtime dependency |
| types-boto3-lite, types-boto3-s3, botocore-stubs, types-s3transfer | 1.44.3, 1.44.0, 1.43.126, 0.19.3 | MIT | Type stubs, development only |

- **Three packages go through [`tools/licence-review.toml`](../../tools/licence-review.toml)**: s3transfer and python-dateutil, read from their licence files on 2026-11-17, and botocore, read on 2026-11-21 (below, with its approval). s3transfer says "Apache License 2.0" with a classifier the gate can't match (its LICENSE.txt is the Apache 2.0 text); python-dateutil says only "Dual License" (its LICENSE puts contributions since 2017-12-01 under Apache-2.0 and all the code under BSD-3-Clause), recorded as `Apache-2.0 AND BSD-3-Clause`.
- **botocore's CA bundle.** botocore's code is Apache-2.0, but its NOTICE puts the Mozilla CA root certificates it ships, `botocore/cacert.pem`, under MPL-2.0: the same file certifi carries. The project lead approved it on certifi's terms on 2026-11-21 ([ADR-0037](../adr/0037-licence-approvals-for-the-backend-stack.md) point 2): used unmodified, and never read, because botocore uses certifi's copy whenever certifi is installed, as it is in 4CE. `tools/licence-review.toml` records botocore as `Apache-2.0 AND MPL-2.0`, and an `[[approved]]` entry names ADR-0037 for exactly that expression.

On 2026-11-21, at commit `b4f3487`, on Linux, with file storage added, `just licences` checked 78 components and scanned 114 files with no problems, and checked the 5 bundled services ([log](../log/2026/11/2026-11-21-wp-f-08-file-storage.md#how-it-was-verified)).

**Model gateway dependencies.** `fource-models` (the [model gateway](../../core/models/README.md)) depends on httpx at runtime; until then only the tests used it. `fource.models` imports it for its client of the model server, and only that package may ([boundaries](repository.md#boundaries)). The lock gains no third-party package: httpx 0.28.1, the version reviewed in [`tools/licence-review.toml`](../../tools/licence-review.toml) (BSD-3-Clause), brings httpcore 1.0.9 (BSD-3-Clause), h11 0.16.0 (MIT), idna 3.20 (BSD-3-Clause), anyio 4.15.1 (MIT) and certifi 2026.7.22 (MPL-2.0, approved by [ADR-0037](../adr/0037-licence-approvals-for-the-backend-stack.md)).

On 2026-12-26, at commit `ac7b6b7a`, on Windows 11, with `fource-models` added, the steps of `just licences` checked 80 components and scanned 139 files with no problems, and checked the 5 bundled services.

**ClamAV** (the [malware scanner](services.md#clamav)) is GPL-2.0-only and runs as a separate, unmodified service: nothing of it is imported, and 4CE's client of its own reaches it over TCP alone. The policy named only AGPL-3.0 for that class, so R4 added ClamAV to it on 2026-12-26 ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)). No Python dependency came with it.

On 2026-12-27, on Windows 11, with ClamAV added, `just licences` checked 81 components and scanned 181 files with no problems, and checked the 6 bundled services.

**pypdfium2** (the default [PDF reader](knowledge.md#reading-a-document)) names no SPDX licence: its metadata says `BSD-3-Clause, Apache-2.0, dependency licenses`. Its own code is `Apache-2.0 OR BSD-3-Clause`; it carries PDFium and the libraries built into it, several under licences the policy doesn't name (the FreeType License, IJG, libpng-2.0, libtiff, HarfBuzz's "Old MIT", Anti-Grain Geometry 2.3, Apache-2.0 with the LLVM exception). The project lead approved them on 2026-12-27 for version 5.16.1 ([ADR-0024](../adr/0024-pdf-readers.md)): `tools/licence-review.toml` records the expression, read from the wheel's licence files that day, and an `[[approved]]` entry names ADR-0024 for exactly it. The musl wheels also carry the GCC runtime under GPL-3.0 with its exception; the expression leaves it out, and 4CE ships no musl build. The credits those licences ask for are in [`core/knowledge/NOTICE`](../../core/knowledge/NOTICE), and the full texts ship inside the package.

**Office readers** (for [Office files](knowledge.md#office-files)), read from each package's metadata and licence files on 2026-12-27: python-docx 1.2.0, openpyxl 3.1.5, python-pptx 1.0.2 and et-xmlfile 2.0.0 (MIT), XlsxWriter 3.3.7 (BSD-2-Clause), lxml 6.2.1 (BSD-3-Clause) and Pillow 13.0.0 (MIT-CMU). Two of their wheels carry more than their metadata names, which the gate doesn't read. The owner's go-ahead of 2026-12-27 approved both for those versions ([ADR-0050](../adr/0050-licences-inside-lxml-and-pillow.md)): each has a `[[package]]` entry with its whole expression and an `[[approved]]` entry naming ADR-0050 for exactly it.

- **lxml**, which python-docx and python-pptx need, has GNU libiconv (LGPL-2.1) statically linked into its own `etree` and `objectify` modules in the Windows and Linux x86-64 wheels. The policy allows LGPL only after an ADR, as a separate process or a dynamic link; ADR-0050 makes an exception for this library, unmodified, exactly as PyPI ships it, with the [LGPL-2.1 text](../../deploy/licences/lgpl-2.1.txt), and a credit and where the source is in [`core/knowledge/NOTICE`](../../core/knowledge/NOTICE). A new lxml passes the gate on its own metadata, so whoever updates it reads its licence files again.
- **Pillow's** wheels carry FreeType, libjpeg-turbo, libpng, libtiff and others, under licences the policy doesn't name; ADR-0050 lists and approves each. Neither wheel bundles GPL or LGPL code: FriBiDi (LGPL) would be loaded from the system at run time, libimagequant (GPL) isn't built in, and the LGPL and GPL parts of XZ are its tools and scripts. The Windows wheel's licence file leaves out [libaom](../../deploy/licences/aom.txt) and [libraqm](../../deploy/licences/raqm.txt), which are compiled into it, so their texts ship with 4CE.

**PyMuPDF** (the [second PDF reader](knowledge.md#pdfs)), 1.28.2 with MuPDF 1.28.2 built in, is used under AGPL-3.0 with no commercial licence, only in `deploy/pdf-helper/`. Read on 2026-12-27: its metadata says `Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License`, and the wheel's one licence file, `COPYING`, holds that line and not the licence's text, so `deploy/pdf-helper/LICENSE` is the AGPL-3.0 text as in `deploy/third-party/grafana/`. It requires no other package. The libraries MuPDF builds in were not read. The helper has a lock of its own, which neither the SBOM nor the gate reads. Run once by hand over the helper's environment, the gate flagged PyMuPDF and the helper itself and passed the 12 other packages, its test tools and what they bring.

On 2026-12-27, on Windows 11, with the Office readers added, `just licences` checked 89 components and scanned 197 files with no problems, and checked the 6 bundled services.

## Decisions

[ADR-0015](../adr/0015-licence-allowlist-and-sbom-gate.md) (the gate), [ADR-0023](../adr/0023-third-party-services.md) (third-party services), [ADR-0037](../adr/0037-licence-approvals-for-the-backend-stack.md) (the approvals) and [ADR-0036](../adr/0036-mpl-build-tools-and-licence-mapping.md) (MPL-2.0 build tools and the licence mapping); those four are proposed. [ADR-0024](../adr/0024-pdf-readers.md) (the PDF readers, PyMuPDF under AGPL and pypdfium2's licences), [ADR-0049](../adr/0049-ingest-and-malware-scanning.md) (ClamAV, and Pillow) and [ADR-0050](../adr/0050-licences-inside-lxml-and-pillow.md) (what lxml's and Pillow's wheels carry) are accepted.
