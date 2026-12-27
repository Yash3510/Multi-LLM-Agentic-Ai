---
title: "Pack system: reading a pack folder safely, and the pack hash"
type: log
status: implemented
owner: R1
updated: 2026-12-28
date: 2026-12-28
branch: wp/WP-PK-02-reader
pr: null
work_package: "WP-PK-02"
author: Yash3510
areas: [core/packs, docs]
tags: [4ce, log, packs]
---

# Pack system: reading a pack folder safely, and the pack hash

## What changed

`fource.packs` can read a pack's folder from the server's disk and name its content with one hash. A pack comes from outside, so every name, type and size in the folder is checked, and nothing in it is run. Nothing calls the reader yet: no route, command or table changes, and no pack is checked against its spec or installed.

- **`read_folder(root, caps)`** gives what `pack.yaml` says and every file as a `PackFile` (its path inside the pack, bytes and SHA-256), in path order. It takes `pack.yaml`, `README.md`, `CHANGELOG.md` and `AGENTS.md` at the top and the folders `contents` names, and refuses any other file or folder, a folder inside the rules folder, odd names, types off the list, symbolic links and Windows junctions, names that differ only in case, Git LFS pointers and anything over a cap. It stops at the first thing it refuses and names its path inside the pack.
- **Each file is read once,** opened without following a link where the system can do that, and only if what is open is the file that was checked. At most one byte past the cap is read.
- **`Caps`:** 1000 files, 8 MiB a file, 32 MiB a pack, folders 6 deep and 200 characters a path. There are no settings.
- **`pack_sha256(manifest, files)`** is the SHA-256 of the sorted `<sha256>  <path>` lines. `pack.yaml` counts as what it says without `signatures`, so signing a version, a comment or the file's layout leaves the hash alone.

The [pack system](../../../architecture/packs.md) page says all of this.

No migration, no ledger type, no setting and no new dependency.

## Why

WP-PK-02, the pack loader, second branch, stacked on [`wp/WP-PK-02-data`](2026-12-28-wp-wp-pk-02-data.md) (`7e8014ef`).

It builds decisions D2 (packs come from a folder), D6 (the pack hash), D13 (the caps) and the security section of the WP-PK-02 design (`pk02-design.md`, kept outside the repository; the build plan is `pk02-plan.md`). The hash leaves the signatures out, which the owner's answer 2 of 2026-12-27 relies on: a later copy of a version can add signatures.

Where it differs from the build plan or goes further:

- **`read_file` and `case_twin` have no underscore,** so the tests can call them under strict pyright. The package does not export them.
- **The open also asks not to wait** (`O_NONBLOCK`), so a pipe put where a file was cannot hold the read.
- **What the system refuses** (a file it will not open, a folder it will not list) is `PackUnreadable` too.
- **Of `contents`, the reader needs only** that it maps each kind to text; the schema check is a later branch's.
- **The folders above a file are not compared** with what the walk saw. The page says so under its known limits.

## Files

| Path | Change |
| --- | --- |
| `core/packs/src/fource/packs/reading.py` | new: the folder reader, `Caps`, `PackFile` |
| `core/packs/src/fource/packs/hashing.py` | new: the pack hash |
| `core/packs/src/fource/packs/__init__.py` | the public API |
| `core/packs/tests/test_reading.py`, `test_hashing.py` | new tests |
| `core/packs/tests/conftest.py` | new: `write_pack`, which writes a pack folder |
| `core/packs/README.md` | the new API |
| `docs/architecture/packs.md` | reading a pack folder, the pack hash, what is still not built |
| `docs/state.md` | pack folders are read now |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The pack tests (`uv run pytest core/packs/tests`) were run again on a copy of each of these commits before the push:

| Tests | At the test commit | At the code commit |
| --- | --- | --- |
| The walk, names, types and links (`5f682a3a`, `d231a7ed`, `9336fd23`; `4fd8d930`, `12a52ab9`) | collection failed: `ImportError`, `read_folder` | 6 failed, 76 passed at `4fd8d930` (names and links); 82 passed at `12a52ab9` |
| One read of each file, within the caps (`25ff32f8`, `1cad3314`; `92cdffbb`) | collection failed: `ImportError`, `Caps` | 93 passed |
| The pack hash (`86e9fdb0`, `dc5959fe`; `ef0885f8`) | collection failed: `ImportError`, `pack_sha256` | 98 passed |
| A refusal gives the path inside the pack (`bab85f44`; `5bdc2426`) | 3 failed, 97 passed | 101 passed, one of them added with the fix |

Broken on purpose, on a copy of `d14fd794`, each then restored:

- Signatures kept in the hash: `test_what_changes_the_hash[a signature]` failed.
- Junctions no longer refused: `test_a_link_is_refused` failed.
- Device and inode no longer compared: `test_a_file_swapped_after_the_walk_is_refused` failed.
- The bytes read no longer counted: `test_a_file_over_its_cap_is_refused_from_the_bytes_read` failed.
- The depth cap removed: the depth case of `test_each_cap_is_enforced` failed.
- A refusal of the pack folder itself no longer told apart from one inside it: two tests failed, those for a folder that cannot be listed and a root that cannot be resolved.

A review before pushing read the branch's changes as they were at `1e6fa9f5`, ran the pack tests (98 passed), ruff and pyright, and found nothing important and three small points: two refusals gave a bare file name, fixed by `5bdc2426`; the README's table left out `PackFile`, fixed by `d14fd794`; and one commit over the size guide, under known limits.

Then, on Windows 11, the recipes of `just check`, one at a time, at `d14fd794`:

- `lint`: 431 files already formatted, ruff clean, pyright 0 errors. `imports`: 17 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 89 components checked, 209 files scanned, 6 bundled services checked.
- `test`: 1677 passed, 125 deselected in 422 s.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/`.
- The PostgreSQL tests were not run: this branch changes no database code. Nor were the Redis and MinIO tests: it changes no Redis or file-store code.

The state page still said that nothing reads a pack folder; `15c5f48c` corrects that sentence, and `repo-check`, `neutrality`, `docs` and `secrets` were run again and pass at it.

**The stack, simulated with `git merge-tree` on both trunks** by the owner's go-ahead of 2026-12-27, with the fourteen accounts branches, the eighteen gateway branches, the twelve ingest branches, `wp/WP-PK-02-data` and this one, at `15c5f48c`:

- on the trunk the stack was built on, `3536a078`: `the whole stack lands in order (as 3fdbc951)`.
- on the trunk as it is now, `origin/4ce-core` at `29f60bcd`: `the whole stack lands in order (as 1c458b43), with docs/log/README.md and docs/state.md merged line by line`. Those two files were merged line by line by that decision; **they will conflict when the stack lands** and have to be sorted out then.

The commit after `15c5f48c` adds only this entry and the log index's row. `tools/docs_check.py --base 7e8014ef` and `tools/repo_check.py --commits 7e8014ef..HEAD` pass with this entry. On Windows the first needs Python's UTF-8 mode (`PYTHONUTF8=1`). **No test called a model,** no model server was started and the live tests were not run.

**Size:** 602 changed lines before this entry, without `uv.lock` (593 added, 9 removed: code 233, tests 315, docs 54), against the build plan's estimate of about 650.

## Decisions

- No ADR is added or followed by this branch. The folder rules and the pack hash will be recorded in ADR-0019, the pack spec, which a later branch of WP-PK-02 writes.
- The owner's answer 2 of 2026-12-27: any valid pack installs, signed or not, and a later copy can add signatures. This branch's part is a hash that signatures do not change.
- The owner's go-ahead of 2026-12-27 covers the two-trunk stack check (above).

Licences: no dependency is added.

## Docs updated

`docs/architecture/packs.md`, `core/packs/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- **Nothing calls the reader yet.** Checking a pack against the specs is the next branch's. No web branch connects anything from this one; the first that will is `wp/WP-UI-13-packs-on-server`, after the registry's routes.
- **Someone who can write in a pack folder while it is read** could swap a folder above a file for a link at the right instant: the file itself is compared with what the walk saw, not the folders above it.
- **Run on Windows only.** There the link test uses junctions, which needed no privilege, and the case test stands in for the comparison, since the file system cannot hold both names. The symbolic link and two-file branches of those tests did not run, and Windows has neither `O_NOFOLLOW` nor `O_NONBLOCK`.
- **The repo check still reads each `pack.yaml` with `yaml.safe_load`,** not with the loader's reader, until a later branch of WP-PK-02 moves it.
- **One commit is over about 100 lines:** `feat(packs): walk a pack folder` (120). It was left whole rather than rewriting the branch.
- **As WP-PK-02 is designed:** no pack activates on a real server before signatures can be checked (WP-PK-03), and none with rules before the rule engine (WP-RL-01); test results are not stored; upgrading an active pack waits for Phase 3; and a pack id is not tied to its author until WP-PK-03, so another author's higher version of the same id could be installed and, once the first is retired, activated.
