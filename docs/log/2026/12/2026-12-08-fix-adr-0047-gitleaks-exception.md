---
title: "Secrets: one gitleaks finding on stand-in data, ignored"
type: log
status: implemented
owner: R1
updated: 2026-12-08
date: 2026-12-08
branch: fix/ADR-0047-gitleaks-exception
pr: null
work_package: ADR-0047
author: Pranay Munj
areas: [tools, apps/web, docs]
tags: [4ce, log, repository]
---

# Secrets: one gitleaks finding on stand-in data, ignored

## What changed

- **`.gitleaksignore`** at the root holds one fingerprint: the `generic-api-key` finding at line 727 of `apps/web/src/lib/data/fake.ts` in commit `38a4f3d`, the fake ledger's made-up checkpoint key id. Nothing broader: no path or rule allowlist, no `.gitleaks.toml`, and the hook and CI are unchanged.
- **[ADR-0047](../../../adr/0047-ignore-one-gitleaks-finding-on-stand-in-data.md)** records the exception, why the value isn't a secret, why the trunk's history isn't rewritten, its scope and the owner's approval.
- **The repo check** allows `.gitleaksignore` at the root, with a test, and [repository.md](../../../architecture/repository.md) lists it beside the secrets check.
- **The stand-in key id** on the fake ledger's checkpoint is now `'4ce0'.repeat(16)`, a visible pattern of the same length, so editing that line can't raise the finding again. The [web data contract](../../../architecture/web-data-contract.md) says stand-in key ids are plainly fake.

## Why

CI on the trunk's `577a9f2` (the merge of steps 7 to 13) failed on all three systems at `just secrets`, the scan of the whole history, on that one value. The scan reads every commit, so changing the line couldn't clear it, and the trunk is published and shared, so its history isn't rewritten. `secrets` runs before the tests, the lint and the browser tests in `just check`, so none of them ran on CI for `577a9f2`. The owner approved the one-finding exception with an ADR on 2026-12-08 ("Yes, approve"), asked through the reviewing session.

## Files

| Path | Change |
| --- | --- |
| `.gitleaksignore` | the one fingerprint |
| `docs/adr/0047-ignore-one-gitleaks-finding-on-stand-in-data.md`, `docs/adr/README.md` | the ADR and its row |
| `tools/repo_check.py`, `tools/tests/test_repo_check.py` | the file allowed at the root, and its test |
| `apps/web/src/lib/data/fake.ts` | the plainly fake key id |
| `docs/architecture/repository.md`, `web-data-contract.md`, `frontend.md`, `docs/state.md` | the docs |

## How it was verified

On macOS (arm64), Node 24.21.0, on this branch, from the trunk at `577a9f2`:

- `tools/tests/test_repo_check.py`, `.gitleaksignore` allowed at the root: failed ("'.gitleaksignore' is not allowed at the root"), then `uv run pytest tools/tests/test_repo_check.py` 29 passed. ruff format and check clean; the repo check reports nothing.
- `npx vitest run src/lib/data/`: 117 passed. Each ledger hash is recomputed from its entry, so the chain stays intact with the new key id, and the fingerprints tests share are constants that nothing derives from the ledger. svelte-check 1569 files, 0 errors, 0 warnings; ESLint and Prettier clean on `fake.ts`.
- Other values the rule could flag in later commits, looked for with a script that applies the rule's pattern and entropy test (3.5 bits) without gitleaks' allowlist, so it flags more:
  - Over every tracked file it flags 56 lines, mostly test and code expressions. CI's scan found one finding in 1,044 commits, and every line in the tree came in through one of them, so gitleaks clears the rest.
  - Of the 64-character hex values in the repository, only the checkpoint's sits under a name the rule looks for. The others are named `hash`, `fingerprint`, `outputs`, `previous` or a digest.
  - After the change, it flags nothing in the ignore file, the ADR, `fake.ts` or the changed docs.
- The rest of `just check`, each recipe run directly on `18a27c82`, as `just` isn't installed here: all 18 passed. ruff format and check, pyright, the import contracts, the repo, neutrality and docs checks, the SBOM, the licence gate, the import scan and the bundle check; pytest 808 passed (97 deselected); the web lint and the design lint; svelte-check 1569 files, 0 errors, 0 warnings; Vitest 714 passed, and the tools' 16; Playwright 98 passed on desktop and tablet.

**Not run:** `just secrets`. pre-commit, Go and gitleaks aren't installed on this machine; running the recipe would mean installing pre-commit and letting it download Go to build gitleaks, which wasn't done without the owner's OK. CI's run on the merge is the first full scan with the ignore file. Also not run: the PostgreSQL, Redis and MinIO test sets.

## Decisions

- The fingerprint alone (commit, file, rule and line), as the owner approved: a path or rule allowlist would hide a real secret.
- The file at the root, where gitleaks reads it by itself, so the hook, its configuration and CI don't change; the repo check's list of root files gains it, with a test.
- `'4ce0'.repeat(16)` keeps the id's length, so the ledger's detail wraps as before. Its entropy is 2 bits, and in the source it's a four-character literal the rule can't match.
- ADR-0047, not 0045: another branch, not yet merged, holds ADR-0045 (company sign-in).
- No row in the log index yet. The notices branches add theirs beside the same top row, so git would see the two branches' rows as one conflict, whichever merged second; the row follows with the next docs change, and the state page and the ADR link this entry meanwhile.

## Known limits and follow-ups

- `just secrets` didn't run here; CI confirms the ignore file.
- After this branch and the notices branches are merged, the next docs change adds this entry's row to the log index. The notices branches' `docs/state.md` still says the finding awaits the owner's decision; `wp/ADR-0035-pitch-demo-second-person`, stacked on them, corrects it.
- The ledger page wasn't opened in a browser with the new id: the preview configuration belongs to another session's folder. The page lists an entry's refs with unchanged code.
