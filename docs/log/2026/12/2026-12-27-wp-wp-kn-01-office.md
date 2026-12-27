---
title: "Knowledge: reading Office files"
type: log
status: implemented
owner: R1
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-KN-01-office
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, apps/server, tools, deploy, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: reading Office files

## What changed

`.docx`, `.xlsx` and `.pptx` files can now be uploaded to a collection, and the worker reads them with python-docx, openpyxl and python-pptx.

- **Three new kinds,** each of which must start with a zip's header.
- **The structure is kept.** A Word file is one page of headings, paragraphs and table rows; a workbook is a page per sheet, a presentation a page per slide. No block has a box, and pictures are not read.
- **A zip is checked before a library opens it:** one whose directory lists more than 10,000 parts, or more than 512 MiB unpacked, is `unreadable`.
- **A file that opens badly** is `unreadable`, "couldn't be read as" a Word, an Excel or a PowerPoint file.
- **New packages:** python-docx, openpyxl and python-pptx, which bring et-xmlfile, lxml, Pillow and XlsxWriter.

No migration, table, route, setting or ledger type.

The lxml and Pillow wheels carry code under licences their metadata doesn't name. The owner's go-ahead of 2026-12-27 approves both for the locked versions ([ADR-0050](../../../adr/0050-licences-inside-lxml-and-pillow.md); Licences, below).

## Why

WP-KN-01, Office files, ninth branch, stacked on [`wp/WP-KN-01-pdf`](2026-12-27-wp-wp-kn-01-pdf.md).

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D3 (the first bytes of an Office file), D8 and D9 (reading in a child process, pages of blocks) and D14 (Pillow), with the unpacked-size cap of 512 MiB. From the owner's answers of 2026-12-26 it carries out answer 4 (Pillow) and answer 6 (a child process with a timeout). From the owner's go-ahead of 2026-12-27 it carries out point 1, the approval of what the lxml and Pillow wheels carry.

Where it differs from the design and the build plan, or adds to them:

- **The count of parts is capped too,** at 10,000; the plan gives no count.
- **Word's wrappers are unwrapped in memory** (content controls, tracked insertions and the like), because python-docx walks past the text inside them.
- **`api.md`, `repository.md`, `state.md` and one server test** change too.
- **The full licence texts are in a new folder, `deploy/licences/`,** not beside the credits: the LGPL-2.1 and libraqm's texts use a word the neutrality check keeps out of `core/`.

## Licences

For R4. Read from each package's metadata and licence files on 2026-12-27: python-docx 1.2.0, openpyxl 3.1.5, python-pptx 1.0.2 and et-xmlfile 2.0.0 (MIT), XlsxWriter 3.3.7 (BSD-2-Clause), lxml 6.2.1 (BSD-3-Clause) and Pillow 13.0.0 (MIT-CMU).

The gate reads only a package's own metadata, and two of these wheels carry more. The branch stopped before its push on that, and the owner answered on 2026-12-27: approve both in a new ADR ([ADR-0050](../../../adr/0050-licences-inside-lxml-and-pillow.md)).

- **lxml** has GNU libiconv (LGPL-2.1) linked into its `etree` and `objectify` modules. ADR-0050 makes an exception for it: unmodified, exactly as PyPI ships it, with the [LGPL-2.1 text](../../../../deploy/licences/lgpl-2.1.txt), a credit notice and where the source is (lxml's sdist, and GNU libiconv 1.18 for the Linux wheels and 1.19 for the Windows wheels, as lxml's build settings name them).
- **Pillow's** wheels carry FreeType, libjpeg-turbo, libpng, libtiff and others. ADR-0050 lists each with its licence and approves them.

**Read for this,** on 2026-12-27: the licence files and compiled modules of both packages' Windows x86-64 and Linux x86-64 wheels for CPython 3.12, Pillow's SBOM, and lxml's sdist (`pyproject.toml`, `buildlibxml.py`, `CHANGES.txt`), fetched through uv without building it; its hash is the lock's. The LGPL-2.1 text is a copy of the `COPYING.LIB` that Git for Windows ships with GNU libiconv. The wheels for macOS, ARM, musl and other Python versions were not read.

**Found while reading:**

- The Windows wheel of Pillow has libaom and libraqm compiled into it, and its licence file names neither. Their texts, taken from the Linux wheel's file, ship in `deploy/licences/`.
- The licences page said the Linux wheel's licence file leaves out Zstandard. It names it, and the page no longer says so.

`tools/licence-review.toml` gains a `[[package]]` entry with the whole expression for each of the two versions, and an `[[approved]]` entry naming ADR-0050 for exactly it; Pillow's entry naming ADR-0049 gives way to it. With the `[[package]]` entries alone `just licences` failed, naming lxml (`LGPL-2.1-only needs a review and an ADR before use`) and Pillow (twelve licences the policy doesn't name); with the approvals it passes.

The credits are in `core/knowledge/NOTICE`, beside pypdfium2's.

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/src/fource/knowledge/parsers/office.py` | new: the three readers and the zip caps |
| `core/knowledge/src/fource/knowledge/kinds.py`, `reader.py` | the three kinds and the zip header; their readers in the child |
| `core/knowledge/pyproject.toml`, `uv.lock` | python-docx, openpyxl, python-pptx |
| `tools/licence-review.toml` | lxml's and Pillow's whole expressions and their approvals |
| `docs/adr/0050-licences-inside-lxml-and-pillow.md`, `docs/adr/README.md` | new: the approval; its row in the index |
| `core/knowledge/NOTICE` | credits for GNU libiconv in lxml, and for Pillow |
| `deploy/licences/lgpl-2.1.txt`, `aom.txt`, `raqm.txt` | new: the licence texts the wheels leave out |
| `core/knowledge/tests/test_office.py`, `test_kinds.py` | new: the readers and the caps; the new kinds |
| `apps/server/tests/test_knowledge.py` | the view lists the Office kinds |
| `docs/architecture/knowledge.md`, `licences.md`, `api.md`, `repository.md`, `docs/state.md`, `core/knowledge/README.md` | Office files |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

Each test commit and the code commit that answers it were run again at those commits:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| Structure and kinds (`200bb221`, typed by `87436b5f`; `8659bba8`, `50804970`), `test_office.py` and `test_kinds.py` | 7 failed, 4 passed | 11 passed |
| The zip caps (`d85ff84a`, `9f1e5504`), `test_office.py` | 2 failed, 3 passed | 5 passed |
| A bad file's reason (`31c231a6`, `d48498a0`), `test_office.py` | 3 failed, 5 passed | 8 passed |
| Wrapped text in a Word file (`fbdf8410`, `8df708b7`), `test_office.py` | 1 failed, 7 passed | 8 passed |

The tests of the sheet and slide page cap and of a workbook that states too small a sheet (`993716b9`), and of a table inside a Word cell (`6c508968`), were written for code already there.

A review before pushing read the branch at `0579979f` and found three things: the licence question above, since answered; the failing commits below, left as they are; and no test of a table inside a Word cell, added (`6c508968`). The commits that carry out the owner's answer (`05b5d187` to `1b8ac446`) came after it and changed documents and licence records only; no second review read them.

**Ten commits fail one server test.** `apps/server/tests/test_knowledge.py::test_the_view_says_who_may_upload` fails at `50804970`, `d85ff84a`, `9f1e5504`, `31c231a6`, `d48498a0`, `fbdf8410`, `8df708b7`, `25f41dc4`, `0554e7fd` and `993716b9`: the first of them adds the three kinds, and the test learns them only in `0579979f`. Each of the branch's commits was run to find this.

Broken on purpose, each then restored:

- The unpacked-size cap raised: the case of zeros failed.
- The cap on parts raised or removed: the case of many parts failed.
- The sheet and slide caps and the reset of a sheet's stated size: 3 tests failed.
- The unwrapping removed: the Word structure case failed.
- A Word cell read without its tables: 1 failed, 10 passed.

The full check and the PostgreSQL tests first ran to the end after the building, the review and its fixes, at `61e87417`, on Windows 11. Until then the checks had been tests of `core/knowledge` and `apps/server`, ruff, pyright, `lint-imports`, the licence, neutrality, repo and docs checks. After the licence commits, the full check ran again at `1b8ac446`, and these are its results:

- `lint`: 411 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 197 files scanned, 6 bundled services checked; run once more on its own, the same.
- `test`: 1527 passed, 125 deselected in 288 s. `tools/tests/test_licence_gate.py`: 14 passed.
- `web-e2e`: 101 passed in 1.7 min.
- **The PostgreSQL tests,** which this branch doesn't need, ran at `61e87417` and not since; the commits after it change documents and licence records only. Three runs: the whole suite, 62 passed and 1 failed; the suite again, 62 passed and 1 failed; then the one test with its pending fix applied for that run and taken out again, 1 passed. Both failures were `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, `['done', 'queued']` where `['done']` was expected, the known timing failure that `fix/WP-F-07-recurring-occurrence-race` explains; that fix is not in this stack. By the owner's go-ahead of 2026-12-27, the step counts as passed. This branch changes nothing in `core/jobs`, `apps/server/src`, the migrations or `test_postgres.py`.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- **The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the first eight ingest branches and this one, at `1b8ac446`:
  - on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as 275014ac)`.
  - on the trunk as it is now, `origin/4ce-core` at `5c7b6c59`, after its Knowledge and Skills merge: `the whole stack lands in order (as 74b76b6a), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

`tools/docs_check.py --base 799c58f2` and `tools/repo_check.py --commits 799c58f2..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`), as the last branch's entry says. The commit after `1b8ac446` changes only this entry. No test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), accepted: ingest, with Pillow approved under MIT-CMU. This branch changes nothing in it.
- [ADR-0050](../../../adr/0050-licences-inside-lxml-and-pillow.md), accepted on the owner's go-ahead of 2026-12-27: what the lxml and Pillow wheels carry.
- The owner's go-ahead of 2026-12-27 also covers the two-trunk stack check and the PostgreSQL test that fails now and then (above).

## Docs updated

`docs/architecture/knowledge.md`, `licences.md`, `api.md`, `repository.md`, `docs/state.md`, `core/knowledge/README.md`, `docs/adr/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The gate holds Pillow's version but not lxml's:** a new lxml passes on its own metadata, so whoever updates it has to read its licence files again (ADR-0050).
- **Nothing checks that the credits and licence texts ship:** whatever packages the program has to carry `core/knowledge/NOTICE` and `deploy/licences/`.
- **For a legal review:** LGPL-2.1 section 6 also asks that the program's terms allow a customer's own changes and the reverse engineering to debug them, and naming where the source is may not be enough on its own.
- **Unverified:** whether lxml's Windows library builds change GNU libiconv; the wheels of other platforms.
- **For R4:** lxml's `isoschematron` stylesheets, two of which its licence file calls unlicensed; ADR-0050 does not cover them, and 4CE does not import that module.
- **The trunk conflict** (above) is in two shared pages and is left for whoever lands the stack.
- **The branch is larger than `AGENTS.md` asks.** Without this entry, `uv.lock` and the licence texts in `deploy/licences/`, it changes 559 lines, against about 400 (the build plan expected about 350).
- **Two commits are over about 100 lines:** `200bb221`, 123 lines of tests, and `05b5d187`, which is mostly the copied LGPL-2.1 text.
- **Left out of the reading:** pictures; in Word, headers, footers, footnotes, comments, text boxes and list numbers; in Excel, chart sheets; in PowerPoint, notes, charts and SmartArt.
- **No test puts an Office file through the upload route and the worker:** the readers, the kinds and the route's list of kinds are tested apart.
- **Run on Windows only.**
