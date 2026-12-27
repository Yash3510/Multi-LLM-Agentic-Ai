---
title: "Model gateway: chat and embedding requests"
type: log
status: implemented
owner: R1
updated: 2026-12-26
date: 2026-12-26
branch: wp/WP-MD-01-requests
pr: null
work_package: "WP-MD-01"
author: Yash3510
areas: [core/models, apps/server, docs]
tags: [4ce, log, models]
---

# Model gateway: chat and embedding requests

## What changed

- **A new package, [`core/models`](../../../../core/models/README.md)** (`fource-models`), the model gateway. So far it holds only what a caller asks a model: nothing in it connects to a server or calls a model.
- **`Message` and `Image`:** a turn is `system`, `user` or `assistant`, with text or images, images on `user` turns only. An image is PNG, JPEG, WebP or GIF, 1 byte to 20 MiB, and its first bytes must match its type.
- **`ChatRequest` and `EmbedRequest`:** `max_tokens` is required; every other setting may be left unset, and one outside what servers agree on is refused when the request is built. An embedding request has 1 to 2048 texts, none blank. A model id that is a file path is refused. The reprs leave out text, images and stop strings.
- **Boundaries:** `fource.models` sits beside `fource.storage` under `fource.server`, neither importing the other; only its public API is imported from outside it; and only it may import `httpx` or `httpcore`. It also joins the Redis and S3 contracts. `apps/server` depends on it.
- **httpx** is now a runtime dependency: the [licences page](../../../architecture/licences.md) names it and what it runs with. The lock gains no third-party package.

## Why

WP-MD-01, the model gateway, second branch, stacked on [`wp/WP-MD-01-settings`](2026-12-26-wp-wp-md-01-settings.md). The callers' types come first, so that the adapters for each server receive only requests every one of them reads the same way.

The code comes from the November prototype of the gateway, a scratch repository outside this one, its commit `0bbac9a`. Changed while porting:

- The code and the README cite ADR-0045, not 0042.
- The docstrings of `types.py` and `__init__.py`, and the README, say only what the package does at this branch: requests, with no results and no calls yet.
- The image cases in `test_messages.py` have names (`56557250`). pytest puts a case's id into the environment variable `PYTEST_CURRENT_TEST`, and on Windows the 20 MiB image's bytes overflowed it.
- On the trunk, `fource.models` joins the S3 contract, which the prototype's base did not have.
- The refusal of a `top_k` out of range names both ends of the range (`d97d12f8`), where the prototype's message named only the lower one.
- Two tests were added (`3e2be749`): a user message of images alone is kept, and a temperature of `True` is refused.

## Files

| Path | Change |
| --- | --- |
| `core/models/pyproject.toml`, `core/models/src/fource/models/` | the new package and its request types |
| `core/models/README.md` | what the package does so far |
| `core/models/tests/` | messages, images and requests (47 cases) |
| `pyproject.toml`, `apps/server/pyproject.toml`, `uv.lock` | the workspace member, the server's dependency and the import contracts |
| `docs/architecture/overview.md`, `docs/architecture/repository.md` | the new package, its layer and who may import httpx |
| `docs/architecture/licences.md` | httpx at runtime, and the gate's counts |
| `docs/log/README.md`, this entry | what changed |

## How it was verified

The tests were written before the code: `test_messages.py` failed with `cannot import name 'Image'`, and `test_requests.py` with `cannot import name 'ChatRequest'`. Before its image cases had names, `test_messages.py` gave 8 passed and 2 errors; with them, 9 passed. The test for the `top_k` message failed on the old message before the message changed. `uv run pytest core/models` now gives 47 passed.

Broken on purpose, each then restored (failures among the 47 tests):

- in `types.py`: the path check removed (7), the image's bytes (2), the blank text (2), the role (1), top-p's range (2), images on `user` turns only (1), the image's size (1) and the stop strings (2);
- images refused on every role (1), text made required (1) and the guard against a `bool` setting removed (1);
- `import httpx` added to `core/storage`: the new contract for HTTP clients broke.

A review before pushing compared the branch with the prototype and found two small things, both fixed: the two added tests and the `top_k` message above.

Then, at `d97d12f8`, on Windows 11, the recipes of `just check`, one at a time:

- `lint`: 320 files already formatted, ruff clean, pyright 0 errors. `imports`: 16 contracts kept, 0 broken. `repo-check`, `neutrality`, `docs` and `secrets` pass.
- `licences`: 80 components checked, 139 files scanned, 5 bundled services checked.
- `test`: 1060 passed, 111 deselected in 244 s. The deselected ones are the PostgreSQL, Redis and MinIO tests, which did not run: this branch changes no database, Redis or file-store code.
- `web-e2e`: 101 passed in 2.3 min (49 desktop, 49 tablet, 3 server).
- `web-lint` and `web-test` were not run: this branch changes nothing in `apps/web/` or `tools/`.
- The stack as it would land, simulated with `git merge-tree`: the fourteen accounts branches, the settings branch and this one, at `d97d12f8`, merge in order on `origin/4ce-core` (`3536a078`) with no conflict.

The commit after `d97d12f8` changes only docs: this entry and the log index. No test called a model, and no model server was started.

## Decisions

- [ADR-0045](../../../adr/0045-model-gateway.md), proposed: the requests serve its points 1 (the package), 4 (explicit requests) and 10 (only `fource.models` imports httpx, and no content in a repr).

## Docs updated

`core/models/README.md` (new), `docs/architecture/overview.md`, `docs/architecture/repository.md`, `docs/architecture/licences.md`, `docs/log/README.md` (this entry's row).

## Known limits and follow-ups

No issues are open for these: as with the earlier entries, they wait for the owner's word.

- Nothing calls a model yet: results, streams, the server link and the adapters come on the next branches.
- `allow_thinking=False` only marks a request; the switch each server is sent arrives with the adapters.
- ADR-0045 waits on R1.
