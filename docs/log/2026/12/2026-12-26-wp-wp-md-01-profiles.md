---
title: "Model gateway: a server's kind, from GETs only"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-profiles
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: a server's kind, from GETs only

## What changed

`profiles.py`, internal to [`core/models`](../../../../core/models/README.md): what differs between the model servers, and how a server's kind is found.

- **One row of data per kind** (`llamacpp`, `ollama`, `vllm`, `lmstudio`, `generic`): the names top-k, min-p and the repetition penalty go under, the switch for thinking, the image types, and whether the floor and shift checks apply to the kind. A setting a server is not known to apply has no name.
- **`detect` uses GETs only,** through the client of the branch before: the list's shape, then a route of the server's own. An answer without a kind's signals moves on to the next probe, and a server that matches none is `generic`.
- **What is kept:** it also says whether to keep the answer: always, except a `generic` whose list named no model.
- **What ends the search:** a refused key, no server, a server error or an answer the client can't read raises the client's error. llama.cpp loading its model is waited out until the deadline.

Nothing runs the search yet, and no request is built from a row: no call reaches a server.

## Why

WP-MD-01, the model gateway, seventh branch, stacked on [`wp/WP-MD-01-link`](2026-12-26-wp-wp-md-01-link.md). Every supported server but Ollama is to be asked through one API, and they differ in field names, switches and checks, so the differences are one table rather than one class per server, and the kind is found without sending a prompt.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `f8a9f4c`. `profiles.py` and `test_profiles.py` are that commit's files, apart from the first fix below, and `test_detect.py` is that commit's with cases added. Changed while porting:

- `owned_by` as a list or an object in the server's list raised `TypeError`; such an owner is now no signal (`63ecbc0b`).
- Cases for what no test held: vLLM's list without its version route (`c38a53b7`), a list where only one model carries its kind's field (`f9de27c9`), and a redirect that names somewhere to go (`b251803a`).
- The port's tests are commits of their own, made before the code.
- The README has a "Server kinds" section, and `overview.md` and `repository.md` say what the package holds now.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/profiles.py` | new: the rows and the detection |
| `core/models/tests/test_profiles.py`, `test_detect.py` | new: their tests |
| `core/models/README.md` | the rows, the order of the GETs and what ends the search |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package holds the profiles and the detection |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code. `test_profiles.py` failed with no module `fource.models.profiles`, and `test_detect.py` with no name `detect` in it. The two cases for an owner that is not a string failed with `TypeError` before the fix (2 failed, 16 passed). `uv run pytest core/models` (without the PostgreSQL, Redis, MinIO and model-server markers) now gives 159 passed, 137 before this branch; 22 are new, 21 in `test_detect.py` and 1 in `test_profiles.py`.

Broken on purpose at `cd223884`, one at a time, each then restored: each of these made at least one of those 22 fail: any home page taken for Ollama's, an owner alone taken for llama.cpp, `generic` kept on an empty list, vLLM accepted without its version route, LM Studio accepted on an empty list, the first list asked without the deadline, no floor check on `generic`, the owners put into a set as sent, redirects followed, and one model's field accepted for the whole list (llama.cpp's router, vLLM and LM Studio, one at a time).

A review before pushing compared the branch with the prototype and found four things, all fixed:

- The crash on an owner that is not a string, which the prototype has too.
- The redirect case could not fail: its 302 named no place to go.
- No test held that every model of a list has to carry its kind's field.
- The README's "an answer that can't be read" could be taken to include a body that is not JSON, which ends nothing (`cd223884`).

Then, at `cd223884`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 336 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 150 files scanned, 5 bundled services checked.
- `test`: 1172 passed, 111 deselected in 192 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: the first run gave 100 passed and 1 failed: in `icons.spec.ts`, the `/ui` test on the tablet project ran out of its 30 s waiting for the network to be idle. The step was run once more, unchanged: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the six earlier gateway branches and this one, at `cd223884`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commits after `cd223884` change only docs: two architecture pages (`7eeca3ec`), this entry and the log index. The tests answer from a stand-in transport: no test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: this serves its point 3 (the kinds, found with GETs only, one row of a profile table for each) and holds the field names and switches its points 4 and 5 are to use.

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing uses either yet: `FOURCE_MODEL_SERVER_KIND` is not read by this code, and the floor and shift checks are not made. The adapters and the gateway come on the next branches.
- The signals and the rows are the prototype's, and no server was asked on this branch. A server or a version that lists its models differently can be found to be `generic`.
- The branch is over the 400 changed lines AGENTS.md gives a pull request, most of them tests.
- ADR-0045 waits on R1.
