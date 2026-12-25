---
title: "Model gateway: what a server's refusal means"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-refusals
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, docs]
tags: [4ce, log, models]
---

# Model gateway: what a server's refusal means

## What changed

`link.py`, internal to [`core/models`](../../../../core/models/README.md): what a model server's refusal means.

- **One error for each refusal,** from its status, its text and the server's kind: a refused key, a model still loading, a full shared context pool, an input that doesn't fit, a busy server, no images, chat or embeddings, a model that is not served, and `model_failed` for anything else. Status 200 stands for an error inside an answer that had begun.
- **The server's text is matched and never copied** into the error, since a server can quote the request in it. From a context refusal only the token counts are kept.
- **`Retry-After`** is read as seconds only when it is one digit from 0 to 5.
- **`ServerKind`** is new and public: `llamacpp`, `ollama`, `vllm`, `lmstudio` and `generic`.

Nothing calls this yet: no code connects to a server or calls a model.

## Why

WP-MD-01, the model gateway, fifth branch, stacked on [`wp/WP-MD-01-streams`](2026-12-26-wp-wp-md-01-streams.md). The same status is a full context on one server and a busy or missing model on another, so a caller can only act on a refusal once it is read per server.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `38c6a1d`. `link.py` is that commit's file unchanged, as are its changes to `types.py`, `__init__.py` and the README's table of types. Changed while porting:

- `test_refusals.py` is that commit's with two cases more (`d5ed5ddf`): a 413 with no text, and a context refusal that gives its counts only as JSON fields.
- The tests are two commits, both before the code.
- The README also has a "Reading refusals" table, the rules in the order the code applies them, and `overview.md` and `repository.md` say the package classes refusals.

## Files

| Path | Change |
| --- | --- |
| `core/models/src/fource/models/link.py` | new: the error a refusal means, and the `Retry-After` reading |
| `core/models/src/fource/models/types.py`, `__init__.py` | `ServerKind`, public |
| `core/models/tests/test_refusals.py` | new: their tests |
| `core/models/README.md` | how a refusal is read |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the package classes refusals too |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code: after each of the two test commits, `test_refusals.py` failed at collection with no name `ServerKind` in `fource.models`. `uv run pytest core/models` now gives 116 passed, 68 before this branch; 48 of them are `test_refusals.py`.

Broken on purpose, each then restored: making a full shared pool `model_unavailable` for every server failed the LM Studio case. With `d5ed5ddf`, removing the 413 rule, the `n_prompt_tokens` pattern or the `n_ctx` pattern each made one test fail.

A review before pushing compared the branch with the prototype and found three small things:

- The 413 rule and the two JSON count patterns could each be removed with every test passing; `d5ed5ddf` adds the cases.
- A server that quotes the request in its refusal can have it classed by the quoted words. The code is left as the prototype has it, and the README now states the limit (`7bcf7b6a`).
- The README did not say that a token count of more than 10 digits is dropped (`6aa066d1`).

Then, at `7bcf7b6a`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 330 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 146 files scanned, 5 bundled services checked.
- `test`: 1129 passed, 111 deselected in 177 s. The deselected ones include the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 1.7 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the four earlier gateway branches and this one, at `7bcf7b6a`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `7bcf7b6a` changes only docs: this entry and the log index. No test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: the classing serves its points 6 (a server's refusal of an input that doesn't fit is `model_context_exceeded`), 8 (which refusals a later call may wait out or retry) and 9 (the errors, and a server's text matched and never copied).

## Docs updated

`core/models/README.md`, `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing reads a real server's refusal yet: the server link and the adapters come on the next branches.
- A phrase is looked for anywhere in the body, so quoted request text can change the class: a bad request quoting "does not exist" reads as `not_served`.
- The texts matched are the ones recorded from llama.cpp's server and Ollama running, and from vLLM's and LM Studio's source and bug reports. A server that words a refusal differently gets whatever its status alone gives.
- ADR-0045 waits on R1.
