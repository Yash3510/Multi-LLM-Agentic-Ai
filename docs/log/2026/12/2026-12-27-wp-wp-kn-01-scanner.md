---
title: "Knowledge: the malware scanner's client"
type: log
status: implemented
owner: R1
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-KN-01-scanner
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, core/common, apps/server, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: the malware scanner's client

## What changed

4CE has a client for clamd, ClamAV's daemon, and `GET /api/health` says whether the scanner answers. Nothing calls the scan yet, so an upload still stays `scanning`, and no clamd is bundled.

- **In `core/knowledge`,** `ClamdScanner` (`scan` and `ping`), `NoScanner` for development without a clamd, `open_scanner`, and two errors: `ScanLimit` (`scan_limit`, a file that can't be scanned whole) and `ScannerUnavailable` (`scanner_unavailable`, no verdict). No message holds what clamd found.
- **What each answer means:** `OK` is `clean`, a signature is `flagged`, a file past clamd's limits raises `ScanLimit`, and anything else, a refused or lost connection and silence raise `ScannerUnavailable`. A file that can't be opened raises its own `OSError`.
- **Five new settings:** `FOURCE_KNOWLEDGE_SCANNER` (`clamav`, or `none`) and `FOURCE_CLAMAV_HOST`, `_PORT`, `_TIMEOUT_SECONDS` and `_MAX_MB`. With the scanner on, a document may not be above `FOURCE_CLAMAV_MAX_MB`.
- **Health** has a new field, `scanner`: `ok`, `unavailable` or `off`. It never changes `status` or the status code.

No migration, no new ledger type and no new third-party package.

## Why

WP-KN-01, ingest, fourth branch, stacked on [`wp/WP-KN-01-upload`](2026-12-27-wp-wp-kn-01-upload.md).

It builds these decisions of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): D4 (clamd's cap on a document) and D5 (the client, what each answer means, health). From the owner's answers of 2026-12-26 it carries out answer 2 (ClamAV in part 1, with a client of 4CE's own). From the review of the design: the scanner is a branch apart from the ClamAV service (F10), and the client's timeout sits above clamd's own scan limit, 120 s unless set and never under 90 (F15). The test that reads `clamd.conf` comes with that file, on the next branch.

Where it differs from the design and the build plan, or adds to them:

- **clamd's answer is read while the file goes out,** not after it. In a throwaway experiment on Windows, against a fake clamd that hung up after the first frame, reading only afterwards lost clamd's size-limit reply in 20 of 20 tries at 1, 8 and 40 MiB.
- **A host's next address is tried after 0.25 s.** On Windows `localhost` is `::1` first, which takes 2 s to refuse, all the time a ping has.
- **An unset knowledge cap follows the smallest cap,** clamd's included, as it already follows the store's. A value that is set above a cap in force is refused.
- **The fake clamd is in `test_scanner.py`,** not in `conftest.py`: no other test uses it yet.

## Files

| Path | Change |
| --- | --- |
| `core/knowledge/src/fource/knowledge/scanner.py` | new: the clamd client, no scanner, what each answer means |
| `core/knowledge/src/fource/knowledge/errors.py`, `__init__.py` | two errors; the public API |
| `core/knowledge/tests/test_scanner.py` | new: the client against a fake clamd in the test's process |
| `core/knowledge/README.md` | the new public API |
| `core/common/src/fource/common/settings.py`, `tests/test_settings.py`, `README.md`, `.env.example` | the scanner's settings; the document cap within clamd's |
| `apps/server/src/fource/server/main.py`, `deps.py`, `routes/health.py` | the scanner in the app and in health |
| `apps/server/tests/conftest.py`, `test_smoke.py`, `test_api.py` | no scanner in other tests; health with one |
| `docs/architecture/api.md`, `knowledge.md` | health's field; malware scanning |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests came before the code, except the one the review added for the reply cap, which was checked by breaking the code. Each test commit and the code commit that answers it were run again at those commits before the push:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| The settings (`dc2e3d95`, `953cdc40`) | 9 failed, 74 passed | 83 passed |
| Frames and a clean answer (`d45b81a3`, `0330ad42`) | collection failed: `ImportError`, `ClamdScanner` | 2 passed |
| Every other answer (`329003df`, `2c2fdfa2`) | collection failed: `ImportError`, `NoScanner` | 13 passed |
| Health (`45bd6617`, `bd652877`) | 7 failed, 80 passed | 311 passed, 62 deselected |

The first three rows are one test file each, the fourth `test_api.py` and then all of `apps/server`. The two collection failures show no result for each test.

A review before pushing read the branch's changes as they were at `bd652877`. It found one test that could not fail for the reason it named: the answer with no end passed with no cap at all, because the fake hung up (`270fd882`). It also found an unopenable file blamed on the scanner (`f4047c67`, whose test failed with the earlier client), two misleading test ids (`58af842a`), and the sizes under known limits.

Broken on purpose at `58af842a`, each then restored:

- No delay before the next address: `test_a_ping_is_not_held_up_by_an_address_that_refuses` failed.
- The answer read only after sending: `test_clamds_reason_is_read_when_it_hangs_up_mid_file` failed.
- A limits reply taken for a signature: the `over-a-limit` case failed.
- No empty frame at the end: 9 of the scanner's 14 tests failed.
- An answer cap of 1 MiB: `test_an_answer_with_no_end_is_given_up_at_the_cap` failed.
- The scanner counted in health's `status`: the `unavailable` case failed.

Then, at `58af842a`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 385 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 81 components checked, 180 files scanned, 5 bundled services checked.
- `test`: 1429 passed, 124 deselected in 244 s.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server).
- The PostgreSQL tests were not run: this branch changes no table and no database code.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eighteen gateway branches, the first three ingest branches and this one, at `58af842a`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `58af842a` adds only this entry and the log index's row. No real clamd was spoken to and EICAR was not tried: that comes with the ClamAV service. No test called a model, no model server was started, and the live tests were not run.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), proposed: ingest and malware scanning. This branch builds its client, not the bundled service.

## Docs updated

`docs/architecture/api.md`, `knowledge.md`, `core/knowledge/README.md`, `core/common/README.md`, `.env.example`, `docs/log/README.md` (this entry's row). `docs/state.md` is unchanged: nothing a person can do has changed.

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **The branch is larger than `AGENTS.md` asks.** It changes 485 lines before this entry, against about 400: tests are 228 of them, code 209 and docs 48. It is kept as one branch, and the owner has not accepted that size.
- **One commit is over about 100 lines:** `2c2fdfa2` changes 115 (`scanner.py` 76 added and 17 removed, `errors.py` 14, `__init__.py` 7 and 1), because it holds both what each answer means, with the two errors, and the changes to how the client talks (reading while sending, the next address). It was left whole rather than rewriting the branch.
- The client has only met the fake clamd. The bundled service, `clamd.conf` and the check that its limits agree with the settings come on `wp/WP-KN-01-clamav`.
- Until then, with the default settings and no clamd listening, health reports the scanner `unavailable` and each call waits for the ping: about 2 s on Windows with `localhost`, measured. `FOURCE_KNOWLEDGE_SCANNER=none` avoids both.
- Nothing calls `scan` yet: the ingest branch does.
