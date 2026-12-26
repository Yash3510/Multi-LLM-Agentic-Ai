---
title: "Knowledge: ClamAV as a bundled service"
type: log
status: implemented
owner: R1
updated: 2026-12-27
date: 2026-12-27
branch: wp/WP-KN-01-clamav
pr: null
work_package: "WP-KN-01"
author: Yash3510
areas: [core/knowledge, deploy, docs]
tags: [4ce, log, knowledge]
---

# Knowledge: ClamAV as a bundled service

## What changed

ClamAV is in the stack as a separate, unmodified service, so `just services` now starts a clamd for the client of the previous branch to reach. **It has never been started:** no image was pulled. Nothing calls the scan yet, so an upload still stays `scanning`.

- **The service** `clamav` in `deploy/compose/core.yml`: clamd alone, as the image's `clamav` user, with no added capability, a read-only root, `/tmp` in memory, no data volume and a `PING` health check, on the internal network. `dev.yml` publishes it on `127.0.0.1:3310`.
- **Its limits** are in `deploy/config/clamav/clamd.conf`. A test holds the port, the size cap and the scan time limit to 4CE's settings.
- **The image** is `clamav/clamav-debian:1.5.5`, pinned by digest, with its bundle folder `deploy/third-party/clamav-debian/`.
- **The licence policy** now allows GPL-2.0-only for ClamAV as an unmodified separate service, and ADR-0049 is marked accepted.

No application code, migration, setting, ledger type or Python or npm package changed.

## Why

WP-KN-01, ingest, fifth branch, stacked on [`wp/WP-KN-01-scanner`](2026-12-27-wp-wp-kn-01-scanner.md).

It builds decision D6 of the WP-KN-01 design (`kn01-design.md`, kept outside the repository): ClamAV as a bundled service. From the owner's answers of 2026-12-26 it carries out answer 2 (ClamAV in part 1, as an unmodified separate service), answer 10 (R4's acceptance of ADR-0049 and ClamAV in the policy table) and answer 13 (signatures come with each 4CE update). From the review of the design it applies F2 (how clamd is run), F7 (that R4 has to accept the policy change), F10 (the service is a branch apart from the client), F15 (clamd gives up before 4CE does) and F16 (check the image's platforms).

Where it differs from the design and the build plan, or adds to them:

- **The Debian image,** as F16 provides: `clamav/clamav:1.5.5` is published for `linux/amd64` alone, while `clamav/clamav-debian:1.5.5` has `amd64`, `arm64` and `ppc64le`.
- **`LICENSE` is not ClamAV's `COPYING.txt`,** which the plan asked for: taking it needs a download. It holds the GPL version 2 as the Free Software Foundation publishes it (18092 bytes, SHA-256 `8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643`).
- **The `NOTICE` is 4CE's own wording,** its copyright line included, and says so.
- **The by-hand checks were not run,** so `services.md` records no memory or start time.
- **`docs/state.md` and `docs/architecture/overview.md` change too:** what `just services` starts has changed.

## Files

| Path | Change |
| --- | --- |
| `deploy/config/clamav/clamd.conf` | new: TCP only, the limits, temporary files in `/tmp` |
| `deploy/compose/core.yml`, `dev.yml` | the `clamav` service; its port in development; the header's name for a bundle folder |
| `deploy/third-party/clamav-debian/` | new: `LICENSE`, `NOTICE`, `VERSION`, `SOURCE` |
| `core/knowledge/tests/test_clamd_conf.py` | new: `clamd.conf` agrees with the settings |
| `docs/adr/0049-ingest-and-malware-scanning.md`, `docs/adr/README.md` | accepted |
| `docs/architecture/services.md`, `licences.md`, `knowledge.md`, `overview.md`, `docs/state.md` | the service, the policy, what has not been checked |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The test came before the file it reads. At `88ab031f` it failed with `FileNotFoundError` on `clamd.conf`; with `bb43ebac` it passed.

Broken on purpose, each then restored, and `test_clamd_conf_agrees_with_the_settings` failed each time: `MaxScanTime 90000`; a `LocalSocket` added; `StreamMaxLength 200M`; `AlertExceedsMax no`.

A review before pushing read the branch's changes as they were at `d74c4102`. It found no important problem, and that the `NOTICE` named no copyright holder, which `34aa27a1` adds.

Read from registry metadata, with nothing pulled: the platforms above (`docker buildx imagetools inspect`), and from the image's build history that it has a `clamav` user (uid 1000), installs `netcat-openbsd` for the health check and runs freshclam when it is built. `docker compose config` accepted `core.yml` with `dev.yml`, with placeholder values and no `.env`. The tag's commit in `SOURCE` comes from `git ls-remote`. The notices tests in `tools/notices` passed (8), and the list built from `deploy/third-party` includes ClamAV 1.5.5.

Then, at `34aa27a1`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 387 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 81 components checked, 181 files scanned, 6 bundled services checked (5 before).
- `test`: 1430 passed, 124 deselected in 248 s.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- The PostgreSQL tests were not run: this branch changes no table and no database code.
- The Redis and MinIO tests did not run: this branch changes no Redis or file-store code.
- `web-lint` and `web-test` were not run whole: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the eighteen gateway branches, the first four ingest branches and this one, at `34aa27a1`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `34aa27a1` adds only this entry and the log index's row. No test called a model, no model server was started, and the live tests were not run.

**By hand, not run:** `command -v clamd` and `id clamav` in the image, `just services` with its start time, memory and `docker inspect`, and EICAR through the real clamd. Each needs the image pulled, which was not done, and no Docker daemon was running.

## Decisions

- [ADR-0049](../../../adr/0049-ingest-and-malware-scanning.md), accepted by R4 on 2026-12-26 (answer 10): ingest and malware scanning. This branch marks it accepted, and adds ClamAV to the policy table of `licences.md`, which that answer covers.
- [ADR-0023](../../../adr/0023-third-party-services.md) (third-party services), followed: unmodified, reached over the network, with its bundle folder.

## Licences

- **The image `clamav/clamav-debian:1.5.5`** (digest `sha256:cae7b04f62d66416f2355847b4b300df1d6c18244a15cc6ec1733665eafac9a4`): ClamAV, GPL-2.0-only, as the design and ADR-0049 record it. ClamAV's own licence files were not read, and neither were those of the libraries and Debian packages in the image.
- No entry was added to `tools/licence-review.toml`.

## Docs updated

`docs/architecture/services.md`, `licences.md`, `knowledge.md`, `overview.md`, `docs/state.md`, `docs/adr/0049-ingest-and-malware-scanning.md`, `docs/adr/README.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Unverified:** that clamd starts read-only with no capability and passes its health check, its start time and memory, and that EICAR is refused through the stack. `just services` waits for every service to be healthy, so it fails if clamd does not get there.
- **The bundle folder is not finished.** `LICENSE` is still to be compared with the `COPYING.txt` of ClamAV's source at `clamav-1.5.5`, and the `NOTICE`'s copyright line (no years, and any earlier holder unchecked) with the source's notices. The licences of the libraries ClamAV bundles (its `COPYING/` folder) are not in the folder.
- **Signatures are as old as the pinned image** until a 4CE update pins a newer one.
- Nothing calls `scan` yet: the ingest branch does.
