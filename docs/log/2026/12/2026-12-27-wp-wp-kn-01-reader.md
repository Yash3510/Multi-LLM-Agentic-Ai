---
title: "Knowledge: reading a document in a child process"
type: log
status: implemented
owner: R1
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-KN-01-reader
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, core/common, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: reading a document in a child process

## What changed

4CE can read a text, Markdown or CSV file into pages of blocks, in a process of its own under one deadline. Nothing calls it yet, so an upload still stays `scanning`.

- **`Reader.read(path, kind, out)`** gives the pages (`Read`), or why not (`Failed`): `unreadable`, `timeout` or `page_limit`, with a sentence for whoever added the file.
- **The child,** `python -I -m fource.knowledge.reader`, takes one request on stdin and leaves `result.json`. On Linux it caps its own memory and CPU time before it opens the file.
- **The answer is checked** against a strict contract before anything believes it, is capped at 256 MiB, and the child's output is discarded, since it can quote the document.
- **Two new settings:** `FOURCE_KNOWLEDGE_MAX_PAGES` (2000) and `FOURCE_KNOWLEDGE_PARSE_SECONDS` (600).

No migration, table, route, ledger type or new third-party package.

## Why

WP-KN-01, ingest, sixth branch, stacked on [`wp/WP-KN-01-clamav`](2026-12-27-wp-wp-kn-01-clamav.md).

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D8 (reading in a child process with one deadline) and D9 (pages of blocks, naming the reader and its version). From the owner's answers of 2026-12-26 it carries out answer 6 (the child process and its timeout). From the review of the design, F9 gives one deadline for a whole read; the fallback reader that shares it comes with the PDF readers.

Where it differs from the design and the build plan, or adds to them:

- **The request carries `seconds`,** which the child needs to limit its own CPU time.
- **`Limits` has no file size cap:** nothing on this branch reads one.
- **The child's output goes to the null device,** instead of being read and capped. It was never to be logged.
- **The memory and CPU limits apply on Linux only,** not on every POSIX system, so macOS has neither.
- **The contract refuses more than the plan lists:** a NUL in a block's text or in the reader's name or version, either of those two over 64 characters, and a page number over 100,000.

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/src/fource/knowledge/contract.py` | new: the request, the result and their checks |
| `core/knowledge/src/fource/knowledge/parsers/` | new: the text, Markdown and CSV parsers |
| `core/knowledge/src/fource/knowledge/reader.py` | new: the child process |
| `core/knowledge/src/fource/knowledge/runner.py` | new: one child under a deadline; `Limits` and `Reader` |
| `core/knowledge/src/fource/knowledge/__init__.py` | the public API |
| `core/knowledge/tests/test_contract.py`, `test_reader.py`, `fixtures/sleeper.py` | new: the contract, real child processes, a child that never answers |
| `core/knowledge/README.md` | the new public API |
| `core/common/src/fource/common/settings.py`, `tests/test_settings.py`, `README.md`, `.env.example` | the two reading limits |
| `docs/architecture/knowledge.md` | reading a document |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code, and each fix from the review holds its own test. Each test commit and the code commit that answers it were run again at those commits before the push:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| The settings (`0e4a9887`, `ce99d5a6`) | 2 failed, 83 passed | 85 passed |
| The contract (`79ddf233`, `f1fe0ca7`) | collection failed: `ImportError`, `ReaderResult` | 16 passed |
| Reading, the deadline and the limits (`1f270bb7`, `7fa681f6`, answered by `dc8a849f`) | collection failed: `ImportError` | 10 passed |

`test_reader.py` could not be imported at any commit from `1f270bb7` to `5331f8cc`: its tests go through `Reader`, which `dc8a849f` adds.

A review before pushing read the branch as it was at `8395cfbf` and found two faults. A line starting with inline code in triple backticks was taken for a code fence, so the headings after it were lost (`020a2ea6`: with the earlier parser, 1 test failed and 9 passed). And the contract passed a result the tables could not store (`6ef5d18b`: with the earlier contract, 4 tests failed and 16 passed).

Broken on purpose at `6ef5d18b`, each then restored:

- No kill at the deadline: `test_a_child_past_its_deadline_is_killed` failed.
- No size cap on the answer: `test_a_result_over_the_cap_is_refused` failed.
- No page limit: the `page_limit` case failed.
- No NUL check in the parsers: the `nul-past-the-head` case failed.
- Headings read inside code fences, or no exemption for tilde fences: the `md` case failed.
- An image allowed when reading: one case of `test_a_result_outside_the_contract_is_refused` failed.
- Page order unchecked: two cases of the same test failed.

Then, at `6ef5d18b`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 396 files already formatted, ruff clean, pyright 0 errors. Pyright for Linux on `core/knowledge`: 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 81 components checked, 6 bundled services checked.
- `test`: 1462 passed, 124 deselected in 253 s.
- `web-e2e`: 101 passed in 1.9 min.
- The PostgreSQL tests were not run: this branch changes no table and no database code.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eighteen gateway branches, the first five ingest branches and this one, at `6ef5d18b`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `6ef5d18b` adds only this entry and the log index's row. No test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), accepted: ingest and malware scanning. This branch changes nothing in it.

## Docs updated

`docs/architecture/knowledge.md`, `core/knowledge/README.md`, `core/common/README.md`, `.env.example`, `docs/log/README.md` (this entry's row). `docs/state.md` is unchanged: nothing a person can do has changed.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The branch is larger than `AGENTS.md` asks.** It changes 674 lines before this entry, against about 400 (the build plan expected about 420): code is 422 of them, tests 216, docs 33 and `.env.example` 3. It is kept as one branch, and the owner has not accepted that size.
- **One commit is over about 100 lines:** `5331f8cc` changes 119 (`runner.py` 105, `__init__.py` 14).
- **The Linux-only parts have never run:** the memory and CPU limits, the kill of the whole process group and the test's check that a grandchild is gone. Everything here ran on Windows.
- **A read can't be cut short from outside:** cancelling the caller still waits for the child to finish or reach its deadline.
- Nothing calls `Reader` yet: the ingest branch does.
