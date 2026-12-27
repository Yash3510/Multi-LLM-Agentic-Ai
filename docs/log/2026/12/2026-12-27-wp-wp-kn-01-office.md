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
areas: [core/knowledge, apps/server, tools, docs]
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

**One licence question is open, and the branch is not to be pushed until R4 answers it** (Licences, below).

## Why

WP-KN-01, Office files, ninth branch, stacked on [`wp/WP-KN-01-pdf`](2026-12-27-wp-wp-kn-01-pdf.md).

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D3 (the first bytes of an Office file), D8 and D9 (reading in a child process, pages of blocks) and D14 (Pillow), with the unpacked-size cap of 512 MiB. From the owner's answers of 2026-12-26 it carries out answer 4 (Pillow) and answer 6 (a child process with a timeout).

Where it differs from the design and the build plan, or adds to them:

- **The count of parts is capped too,** at 10,000; the plan gives no count.
- **Word's wrappers are unwrapped in memory** (content controls, tracked insertions and the like), because python-docx walks past the text inside them.
- **`api.md`, `repository.md`, `state.md` and one server test** change too.

## Licences

For R4. Read from each package's metadata and licence files on 2026-12-27: python-docx 1.2.0, openpyxl 3.1.5, python-pptx 1.0.2 and et-xmlfile 2.0.0 (MIT), XlsxWriter 3.3.7 (BSD-2-Clause), lxml 6.2.1 (BSD-3-Clause) and Pillow 13.0.0 (MIT-CMU). `tools/licence-review.toml` gains one `[[approved]]` entry, Pillow as MIT-CMU under ADR-0049. Without it the gate fails with `pillow 13.0.0: 'MIT-CMU' is not a licence the policy names`.

**Open.** The gate reads only a package's own metadata, so it passes what two of these wheels carry inside, and neither point is approved:

- **lxml,** which python-docx and python-pptx need, has GNU libiconv (LGPL-2.1) linked into its `etree` and `objectify` modules in the Windows and the Linux x86-64 wheels. The policy allows LGPL only after an ADR, as a separate process or a dynamic link, so this does not fit that rule as written.
- **Pillow's** wheel carries FreeType, libjpeg-turbo, libpng, libtiff, HarfBuzz and others, under licences the policy doesn't name. ADR-0049 approves Pillow under MIT-CMU alone; pypdfium2's libraries of the same kind had an approval of their own.

The macOS and ARM wheels were not read. [Licences](../../../architecture/licences.md) holds the same facts. Two ways were seen: approve both in a new ADR, or read `.docx` and `.pptx` with the standard library's zip and XML modules, which drops lxml (openpyxl does not need it) and leaves Pillow to approve. Neither is decided.

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/src/fource/knowledge/parsers/office.py` | new: the three readers and the zip caps |
| `core/knowledge/src/fource/knowledge/kinds.py`, `reader.py` | the three kinds and the zip header; their readers in the child |
| `core/knowledge/pyproject.toml`, `uv.lock` | python-docx, openpyxl, python-pptx |
| `tools/licence-review.toml` | Pillow's approval entry |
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

A review before pushing read the branch at `0579979f` and found three things: the licence question above, open; the failing commits below, left as they are; and no test of a table inside a Word cell, added (`6c508968`).

**Ten commits fail one server test.** `apps/server/tests/test_knowledge.py::test_the_view_says_who_may_upload` fails at `50804970`, `d85ff84a`, `9f1e5504`, `31c231a6`, `d48498a0`, `fbdf8410`, `8df708b7`, `25f41dc4`, `0554e7fd` and `993716b9`: the first of them adds the three kinds, and the test learns them only in `0579979f`. Each of the branch's commits was run to find this.

Broken on purpose, each then restored:

- The unpacked-size cap raised: the case of zeros failed.
- The cap on parts raised or removed: the case of many parts failed.
- The sheet and slide caps and the reset of a sheet's stated size: 3 tests failed.
- The unwrapping removed: the Word structure case failed.
- A Word cell read without its tables: 1 failed, 10 passed.

The full check and the PostgreSQL tests first ran to the end after the building, the review and its fixes, at `61e87417`, on Windows 11. Until then the checks had been tests of `core/knowledge` and `apps/server`, ruff, pyright, `lint-imports`, the licence, neutrality, repo and docs checks.

- `lint`: 409 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 197 files scanned, 6 bundled services checked.
- `test`: 1527 passed, 125 deselected in 317 s.
- `web-e2e`: 101 passed in 1.9 min.
- **The PostgreSQL tests did not pass clean.** Two runs, each 62 passed and 1 failed: `test_two_workers_leave_one_recurring_occurrence_per_organisation_on_postgres`, `['done', 'queued']` where `['done']` was expected. It is the known timing failure that `fix/WP-F-07-recurring-occurrence-race` explains; that fix is not in this stack. With its change to the test applied for one run and then taken out, the test passed. This branch changes nothing in `core/jobs`, `apps/server/src`, the migrations or `test_postgres.py`.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- **The stack does not land on the trunk as it is now.** Simulated with `git merge-tree`, on `origin/4ce-core` at `5c7b6c59`, after its Knowledge and Skills merge, it stops at the first accounts branch: `docs/log/README.md` and `docs/state.md` conflict, and they are the only files that do when this branch is merged with the trunk directly. On the trunk as it was for the last branch (`3536a078`), the fourteen accounts branches, the eighteen gateway branches, the first eight ingest branches and this one, at `61e87417`, merge in order with no conflict.

`tools/docs_check.py --base 799c58f2` and `tools/repo_check.py --commits 799c58f2..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`), as the last branch's entry says. The commit after `61e87417` adds only this entry and the log index's row. No test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), accepted: ingest, with Pillow approved under MIT-CMU. This branch changes nothing in it.
- The licence question above: open.

## Docs updated

`docs/architecture/knowledge.md`, `licences.md`, `api.md`, `repository.md`, `docs/state.md`, `core/knowledge/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The licence question** (above) comes first.
- **The trunk conflict** (above) is in the accounts branches' two shared pages and is left for whoever lands them.
- **The branch is larger than `AGENTS.md` asks.** It changes 413 lines before this entry, `uv.lock` aside, against about 400 (the build plan expected about 350): tests are 202 of them, code and configuration 168 and docs 43.
- **One commit is over about 100 lines,** tests alone: `200bb221` changes 123.
- **Left out of the reading:** pictures; in Word, headers, footers, footnotes, comments, text boxes and list numbers; in Excel, chart sheets; in PowerPoint, notes, charts and SmartArt.
- **No test puts an Office file through the upload route and the worker:** the readers, the kinds and the route's list of kinds are tested apart.
- **Run on Windows only.**
