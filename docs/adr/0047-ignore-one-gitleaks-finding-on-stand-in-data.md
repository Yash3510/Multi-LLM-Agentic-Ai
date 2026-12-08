---
title: "Ignore one gitleaks finding on stand-in data"
type: adr
status: implemented
owner: R1
updated: 2026-12-08
covers: []
tags: [4ce, adr]
number: 47
decision_status: accepted
superseded_by: null
---

# ADR-0047: Ignore one gitleaks finding on stand-in data

## Context

`just secrets` and CI run gitleaks over the branch's whole history (the `gitleaks-history` hook, `gitleaks git --redact --verbose --log-opts=HEAD`). On the merge of steps 7 to 13 (`577a9f2`, 2026-12-08) it failed on Linux, Windows and macOS with one finding in 1,044 commits: the `generic-api-key` rule at line 727 of `apps/web/src/lib/data/fake.ts` in commit `38a4f3d`, the web app's ledger (step 12).

The value isn't a secret. It's stand-in data in the web app's demo source: the fake ledger's checkpoint entry names the key that signed it by a made-up 64-character hex id, under the name `key`. The rule looks for a long value after a word such as `key`, and a random hex id passes its entropy test. No key exists behind it, and nothing signs with it.

Changing the line can't clear the finding: the scan reads every commit, and `38a4f3d` keeps the value. Rewriting history would, but the trunk is published and shared, with branches and clones built on it, so its history is never rewritten. And as `secrets` runs before the tests, the lint and the browser tests in `just check`, a red scan hides every later recipe's result on CI.

## Decision

1. **`.gitleaksignore` at the root holds one line:** that finding's fingerprint, its commit, file, rule and line: `38a4f3d1c2f31fde7153f443d45524a971526335:apps/web/src/lib/data/fake.ts:generic-api-key:727`. gitleaks reads the file from the root by itself, so the hook, its configuration and CI don't change.
2. **Nothing broader:** no path or rule is allowlisted, and there's no `.gitleaks.toml`. The same value in another commit, the rule anywhere else, or a real secret anywhere is still found.
3. **The stand-in value changes** in the same branch to one that can't read as a key: `'4ce0'.repeat(16)`, a visible pattern of the same length, far below the rule's entropy threshold, so editing that line again raises no new finding.
4. **No other stand-in is at risk now.** No other 64-character hex value in the repository sits under a name the rule looks for (such as `key`, `token`, `secret` or `password`); the others are named `hash`, `fingerprint`, `outputs`, `previous` or a digest.
5. **Stand-in key ids are obviously fake** from now on, a visible pattern or a short word, never a random-looking value, as the [web data contract](../architecture/web-data-contract.md) says.
6. **The repo check allows `.gitleaksignore` at the root** (`tools/repo_check.py`, [repository.md](../architecture/repository.md)).

## Alternatives considered

| Option | Why not |
| --- | --- |
| Rewrite the trunk's history to drop the value | The trunk is published and shared; rewriting it breaks every branch and clone built on it |
| Allowlist the file, or the rule, in a `.gitleaks.toml` | Would hide a real secret later added to that file, or anywhere the rule would catch one |
| Change the value only | The scan reads every commit, and `38a4f3d` would still fail it |
| Scan only the commits after a given one | Changes the hook and CI, and a secret in older history would no longer be found |

## Consequences

- `just secrets` and CI pass this one finding; any other finding still fails them.
- The ignore file names one commit, file and line in history, so it never needs changing unless another false finding is approved, each with an ADR of its own.
- If a later gitleaks stopped reading `.gitleaksignore`, the scan would fail again rather than pass silently.
- gitleaks and pre-commit aren't installed on the machine where this branch was made, so `just secrets` didn't run there; CI is the first full run with the ignore file.

## Status

Accepted on 2026-12-08: the project owner approved this one-finding exception and its ADR ("Yes, approve"), asked through the reviewing session. Implemented on `fix/ADR-0047-gitleaks-exception` ([work log](../log/2026/12/2026-12-08-fix-adr-0047-gitleaks-exception.md)).
