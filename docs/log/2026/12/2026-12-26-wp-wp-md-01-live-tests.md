---
title: "Model gateway: tests against a real model server, by hand"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-live-tests
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: tests against a real model server, by hand

## What changed

[`core/models`](../../../../core/models/README.md) has tests that run its gateway against a real model server.

- **`core/models/tests/test_live.py`**, nine tests with a new `modelserver` marker: the server's kind and model list, thinking off and on, a stream, an over-long prompt refused, `top_k` applied or named as unapplied, a text model refusing an image, unit-length vectors and an over-long text refused, an image read, and Ollama keeping a model that another client loaded.
- **`just test-modelserver`** runs them, by hand only. `just test`, and so `just check`, now leaves them out, and CI never runs them.
- **The server and the model ids come from the environment** (`FOURCE_TEST_MODEL_*`), so no model id is in a tracked file. A selected test that lacks its server or model fails, it never skips.
- **[Model gateway](../../../architecture/models.md#live-tests)** says how to run them against llama.cpp's server and Ollama, started natively or in containers, and against a server already running.

Nothing in 4CE calls a model yet.

## Why

WP-MD-01, the model gateway, seventeenth branch, stacked on [`wp/WP-MD-01-server`](2026-12-26-wp-wp-md-01-server.md). The other tests play each kind of server with a stand-in, which shows what the gateway does with an answer, not that a real server answers that way.

The code comes from the November prototype of the gateway, a scratch repository outside this one: its commit `a9ff007` and the rename of one test that it had not committed yet. Changed while porting:

- The test file is committed in three parts. The marker is registered in the commit after them, so collecting them fails until then.
- The Ollama check is now `test_ollama_keeps_a_model_another_client_loaded`, in a commit of its own (`45adaccf`): its old name matched `-k chat`, so choosing the chat tests on another server ran it and failed. So the page says six chat tests, not the seven the task plan drafted, and needs no `-k` expression with spaces.
- `just test` keeps leaving out the MinIO tests, and now the model-server tests too.
- The package's README gives `uv run pytest core/models -m "not modelserver"`, since the live tests fail without a server.
- The page also describes servers started natively, one llama.cpp server for each role, and Ollama with a model store of its own.

## Files

| Path | Change |
| --- | --- |
| `core/models/tests/test_live.py` | new: the nine live tests |
| `pyproject.toml`, `justfile` | the `modelserver` marker, `just test` without it, `just test-modelserver` |
| `docs/architecture/models.md` | new section on the live tests; what is unverified and the acceptance list brought up to date |
| `docs/architecture/repository.md` | the two recipes |
| `core/models/README.md` | the tests' section |
| `docs/state.md` | the recipe, in the gateway's paragraph |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

**The live tests ran against this branch's code after its first push and all passed: 14 of 14 on llama.cpp's server and 9 of 9 on Ollama ([below](#the-run-on-this-branchs-code)).** No model server was started before that push.

With the test file added and no marker yet, `uv run pytest core/models` stopped at collection: ``'modelserver' not found in `markers` configuration option``. With the marker and no `FOURCE_TEST_MODEL_*` variable set, `just test-modelserver` gave nine errors and no skip, each saying `FOURCE_TEST_MODEL_URL is not set`, and reached no server. Collecting without running gives six tests for `-k chat`, one each for `-k embed`, `-k vision` and `-k ollama`, and nine in all. Before the rename `-k chat` collected seven.

A review before pushing compared the test file with the prototype's, checked that neither `just test` nor the PostgreSQL job picks up a live test, and checked the new pages against the test file and the earlier run below. It found one small thing in the docs, changed: the new section said llama.cpp's server serves one model for each instance, though the same page describes its router mode (`b7456904`).

Then, at `b7456904`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 357 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 160 files scanned, 5 bundled services checked.
- `test`: 1323 passed, 120 deselected in 214 s. The deselected ones include the nine live tests and the PostgreSQL, Redis and MinIO tests.
- `web-e2e`: 101 passed in 1.9 min (49 desktop, 49 tablet, 3 server).
- The PostgreSQL, Redis and MinIO tests did not run: this branch changes no database, Redis or file-store code.
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the sixteen earlier gateway branches and this one, at `b7456904`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `b7456904` adds only this entry and the log index's row.

### An earlier run, on the code before the port

On 2026-12-26 the same test file was run against the gateway as the prototype had it, on a laptop with an RTX 4050 Laptop GPU (6 GB) and Windows 11, with every server started natively on 127.0.0.1 and every model on the GPU. Five of the package's source files have changed since, while porting, so this run does not show that the code on this branch passes. Each model is named by its role and the start of its file's SHA-256.

llama.cpp's server, build b13712 (commit `0376b39f9`):

| Tests | Model | Result |
| --- | --- | --- |
| `-k chat` | chat, a first model (`061b54da`) | 6 passed, 247 deselected in 5.07 s |
| `-k embed` | embedding (`263215c3`) | 1 passed, 252 deselected in 3.77 s |
| `-k vision` | vision (`2a31195d`, its projector `7e943f7c`) | 1 passed, 252 deselected in 3.87 s |
| `-k chat` | chat, a second, larger model (`7485fe6f`) | 6 passed, 247 deselected in 6.07 s |

Ollama 0.40.26, with a model store of its own, all the tests in one run:

| Chat model | Embedding and vision models | Result |
| --- | --- | --- |
| `3d0b7905` | `797b70c4`; `2a31195d` with `7e943f7c` | 9 passed, 244 deselected in 19.39 s |
| `7f403014`, a smaller one, run first | the same | 9 passed, 244 deselected in 273.56 s, most of it the first load and the first answer |

No test failed in these runs.

### The run on this branch's code

On 2026-12-26, from 21:09 to 21:10, after the push, the live tests ran against the code at `f8ed370e` on the same laptop, with the same server builds, models and settings as the earlier run, and no game running: about 1.1 GB of GPU memory was in use before each run. The servers ran natively, as [the page](../../../architecture/models.md#live-tests) describes: llama.cpp's server started once for each of the chat, embedding and vision models, each with `--alias`, and Ollama with a model store of its own. Each listened on 127.0.0.1 only, at below-normal priority, and was stopped after its run. The command was `uv run pytest core/models -m modelserver -k <share> -v`, without `-k` for Ollama.

llama.cpp's server, build b13712 (commit `0376b39f9`):

| Tests | Model | Result |
| --- | --- | --- |
| `-k chat` | chat, the first model (`061b54da`) | 6 passed, 306 deselected in 3.31 s |
| `-k embed` | embedding (`263215c3`) | 1 passed, 311 deselected in 0.69 s |
| `-k vision` | vision (`2a31195d`, its projector `7e943f7c`) | 1 passed, 311 deselected in 0.91 s |
| `-k chat` | chat, the second, larger model (`7485fe6f`) | 6 passed, 306 deselected in 2.67 s |

With the first chat model the server was ready in 4 s and took 2.3 GB of GPU memory; with the second, 3 s and 3.1 GB.

Ollama 0.40.26, all the tests in one run, ready in 16 s:

| Chat model | Embedding and vision models | Result |
| --- | --- | --- |
| `3d0b7905` | `797b70c4`; `2a31195d` with `7e943f7c` | 9 passed, 303 deselected in 11.59 s |

No test failed and none was run again. vLLM, LM Studio, Bionic and generic servers were not run.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: these tests are for checking what it says of real servers.
- None new.

## Docs updated

`docs/architecture/models.md`, `docs/architecture/repository.md`, `core/models/README.md`, `docs/state.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- vLLM, LM Studio, Bionic and generic servers have not been run.
- The page's container commands were not run for this branch.
- ADR-0045 waits on R1.
