---
title: "Knowledge: the second PDF reader, a program of its own"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-KN-01-pdf-helper
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [deploy, tools, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: the second PDF reader, a program of its own

## What changed

PDFs now have two readers. pypdfium2 reads them as before; PyMuPDF, used under AGPL-3.0, is the second, in a program of its own that 4CE starts as a child process and imports nothing of.

- **`deploy/pdf-helper/`** is that program: `fource-pdf-helper`, AGPL-3.0-or-later, with its own `pyproject.toml`, lock and environment, outside the uv workspace. It answers the same contract as the pypdfium2 child: lines of text boxed as the page is shown, and PNGs of pages for OCR.
- **It is optional.** `just pdf-helper` installs it and `FOURCE_KNOWLEDGE_PDF_HELPER` names its file; unset, there is one reader, as before. `just pdf-helper-test` runs its tests. Neither recipe is part of `just check` or CI.
- **The licence gate and the import scan lost their commercial exception:** PyMuPDF in the workspace now fails like any AGPL library. The scan also fails an import of a package the SBOM gives no licence for, which is how the SBOM lists PyMuPDF.
- **`AGENTS.md:46-47`** and the policy table of the licences page allow PyMuPDF in that one folder. ADR-0024 is marked accepted.

No new setting, table, migration, route or dependency of the workspace: the settings that name the helper were already there, and the root `uv.lock` is unchanged.

## Why

WP-KN-01, the second PDF reader, twelfth and last backend branch, stacked on [`wp/WP-KN-01-retry-remove`](2026-12-28-wp-wp-kn-01-retry-remove.md).

It builds decision D10 of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): two interchangeable PDF readers. From the owner's answers of 2026-12-26 it carries out answer 5 (both readers, PyMuPDF under AGPL-3.0 with no commercial licence), answer 9 (the change to `AGENTS.md`) and answer 10 (R4's acceptance of ADR-0024, and the gate, the import scan and the policy table that go with it). From the review of the design it applies F7 (R4 has to accept the change, since it amends the policy) and F10 (branch size is counted without licence texts and lock files).

Where it differs from the design and the build plan, or adds to them:

- **The import scan fails a package with no recorded licence.** The design only took the commercial exception out. That alone let `import fitz` through: PyMuPDF's metadata names no SPDX id and no licence classifier, so its SBOM entry has no licence, and an empty licence is not a denied one.
- **The helper refuses** what MuPDF opens as something other than a PDF, and a file behind a password. It strips NUL characters, which the contract refuses.
- **The helper's `LICENSE`** is a copy of the AGPL-3.0 text in `deploy/third-party/grafana/`, because the PyMuPDF wheel's `COPYING` holds only a line naming the two licences.
- **The project's commit carries a module of one line,** because `uv_build` can't build a project without one.
- **The helper's tests** hold the request and the answer to the schema, and add the locked file, the file that isn't a PDF and the NUL.
- **The offline install was rehearsed with the network still on** (below).

## Files

| Path | Change |
| --- | --- |
| `deploy/pdf-helper/` | new: `pyproject.toml`, `uv.lock`, `LICENSE`, `NOTICE`, `SOURCE`, `README.md`, `src/pdf_helper/__init__.py`, `tests/test_pdf_helper.py` |
| `tools/licence_gate.py` | the commercial exception removed |
| `tools/import_scan.py` | the commercial libraries and their paths removed; a package with no recorded licence fails |
| `tools/tests/test_licence_gate.py`, `test_import_scan.py` | two tests replaced, one added |
| `AGENTS.md` | lines 46-47, now three lines: PyMuPDF is the one exception, only inside `deploy/pdf-helper/` |
| `justfile` | `pdf-helper`, `pdf-helper-test` |
| `.env.example` | the comment on the helper's setting |
| `docs/adr/0024-pdf-readers.md`, `docs/adr/README.md` | accepted, with the program's files |
| `docs/architecture/knowledge.md`, `licences.md`, `repository.md`, `services.md`, `docs/glossary.md` | the helper, the policy and the scan |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Test first, at each test commit and at the code that answers it. These were run while building and fixing, before the branch was moved onto the previous one; the move changed none of these files.

| Tests | Before the code | With the code |
| --- | --- | --- |
| The gate refuses PyMuPDF (`f1b905f8`; `cc62f894`), `test_licence_gate.py` | 1 failed, 13 passed | 14 passed |
| The scan refuses it (the same commits), `test_import_scan.py` | 5 failed, 1 passed | 6 passed |
| The helper meets the contract (`2e20320f`; `3c1611c1`), `test_pdf_helper.py` | 8 of 8 failed (`main` couldn't be imported) | 8 passed |
| A package with no licence (`fd7bd222`; `aa4188c2`), `test_import_scan.py` | 1 failed, 6 passed | 7 passed |

Broken on purpose while building and reviewing, each then restored:

- PyMuPDF put back among the packages the gate skips: the new gate test failed.
- The helper without the page's rotation: the turned-page test failed.
- The helper without its check that the file is a PDF: the case with a picture failed.
- The helper without its check for a password: the locked case failed.
- The helper without the removal of NUL: the test of the lines failed.

**By hand,** on Windows 11:

- `just pdf-helper-test`: 8 passed, run again after the branch was moved.
- **The installed helper through 4CE's own `Reader`,** on a turned PDF: 2 pages read, the second textless, 2 PNGs rendered, and a broken file reported `unreadable`.
- **The two readers on pages with an offset crop box,** at 0 and 90 degrees: the same page sizes, and boxes within about 4 points.
- **The offline install, rehearsed.** A connected `uv sync --locked --no-dev --directory deploy/pdf-helper` filled a fresh uv cache. A second copy of the helper then installed from it with `UV_OFFLINE=1`, `UV_PYTHON_DOWNLOADS=never` and a proxy that answers nothing, and the program it installed read a PDF and exited 0. The same command with an empty cache failed to get PyMuPDF, as it should. **The network was not switched off,** and it was one machine, not a build machine and a server, so the design's "networking off" step is still unverified.

A review before pushing read the whole branch as first built, up to `7fa55fbd` (its hash after the move); the licence text was compared byte for byte with the one it copies, and the helper's lock was checked only for its packages and their sources. It found one important problem and one small one. The important one: the import scan, on its own, no longer refused `import fitz` or `import pymupdf`, although ADR-0024 says it does, and the new test passed only because it gave the scan a licence the SBOM doesn't have (fixed, `fd7bd222`, `aa4188c2`). `just licences` as a whole still failed, through the gate. The small one: the helper's README miscounted its licence files and named PyMuPDF's licence wrongly (fixed, `1293196c`). No second review read the fixes.

**The full check and the PostgreSQL tests first ran in this step,** after the building, the review and its fix. Until then the checks had been the touched tests, ruff, pyright on `tools/`, `lint-imports`, `just licences` while building, and the repo, neutrality and docs checks. All ran on Windows 11, at `1293196c`:

- `lint`: 420 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`, with a new SBOM: 89 components checked, 201 files scanned, 6 bundled services checked.
- `test`: 1592 passed, 125 deselected in 429 s.
- `web-e2e`: 101 passed in 2.0 min.
- **The PostgreSQL tests:** 63 passed, 1654 deselected in 56 s, on the first run. This branch changes no database code.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- **The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the first eleven ingest branches and this one, at `1293196c`:
  - on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as 052245a1)`.
  - on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as 96cd23d5), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The branch was built on the previous one's code and moved onto its pushed tip before these checks. `knowledge.md`, `licences.md` and `repository.md` conflicted in that move; both sides were kept.

`tools/docs_check.py --base fe58c064` and `tools/repo_check.py --commits fe58c064..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`), as earlier entries say. **No test called a real model,** and the live tests were not run.

## Licences

- **PyMuPDF 1.28.2,** with MuPDF 1.28.2 built in: used under AGPL-3.0, with no commercial licence. Read on 2026-12-27 from the wheel's `METADATA` (`Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License`) and its one licence file, `COPYING`, which holds that line only. It requires no other package. The commits `SOURCE` names were looked up with `git ls-remote`.
- **The libraries built into MuPDF were not read.**
- **The helper's other 12 packages,** its test tools and what they bring, passed the gate, run once by hand over the helper's environment; it flagged only PyMuPDF and the helper.
- **No `tools/licence-review.toml` entry is added:** neither the SBOM nor the gate reads the helper's lock.

## Decisions

- **`AGENTS.md:46-47`:** the owner's go-ahead of 2026-12-26 (answer 9) is the approval `AGENTS.md` requires for this one change. Nothing else in the file changed.
- **[ADR-0024](../../../adr/0024-pdf-readers.md), accepted by R4 on 2026-12-26** (answer 10), and marked so here. The same decision covers the licence gate, the import scan and the policy table of [licences](../../../architecture/licences.md).
- **Two tests in `tools/tests` are replaced because of that decision** (`AGENTS.md:54-55`): `test_a_commercially_licensed_library_passes` by `test_pymupdf_is_refused_like_any_agpl_library`, and `test_a_commercial_library_only_where_its_adapter_lives` by `test_pymupdf_may_be_imported_nowhere_in_the_workspace`.
- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), accepted: ingest. This branch changes nothing in it.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

## Docs updated

`AGENTS.md`, `docs/adr/0024-pdf-readers.md`, `docs/adr/README.md`, `docs/architecture/knowledge.md`, `licences.md`, `repository.md`, `services.md`, `docs/glossary.md`, the helper's `README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The offline install has not run with networking off,** nor from one machine to another.
- **Unverified on Linux and macOS:** installing the helper there, and its memory and CPU limits, which only Linux sets.
- **The helper is outside the checks:** ruff reads it, but pyright, `just test` and CI don't reach `deploy/`.
- **Dependabot watches uv at the root only,** so `deploy/pdf-helper/uv.lock` gets no automatic updates, and the gate doesn't read it: a new PyMuPDF is read by a person. CI's configuration is for people.
- **ADR-0015 point 3 still describes the old import scan.** It is proposed, and ADR-0024 records that it amends it.
- **The web app is not affected:** nothing on screen depends on which reader read a file.
- **Run on Windows only.**
