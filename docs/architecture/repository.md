---
title: Repository layout and working rules
type: architecture
status: active
owner: R1
updated: 2026-12-25
covers:
  - justfile
  - pyproject.toml
  - tools/repo_check.py
  - .editorconfig
  - .gitattributes
  - .gitignore
  - .gitleaksignore
  - .pre-commit-config.yaml
  - .github/workflows/ci.yml
  - .github/dependabot.yml
  - tools/commit_words.py
  - tools/scaffold.py
  - tools/sync.py
  - tools/dev/env.py
tags: [4ce, architecture, repository]
---

# Repository layout and working rules

One repository holds all of 4CE: code, packs, tests, docs and deployment. **Every file has exactly one obvious home.** If a file's home isn't obvious, the structure is wrong, not the file: raise it in review and fix the structure, with an ADR if the layout changes.

[`tools/repo_check.py`](../../tools/repo_check.py) enforces the checkable rules on this page (`just repo-check`).

## Layout

Folders marked _planned_ don't exist yet; they arrive with their work packages.

| Path | Holds | State |
| --- | --- | --- |
| `.github/` | `CODEOWNERS`, `pull_request_template.md`, `ISSUE_TEMPLATE/`, `dependabot.yml`, `workflows/` | partly built |
| `.obsidian/` | shared vault settings only: `app.json`, `core-plugins.json`, `templates.json` | built |
| `apps/server/` | the FastAPI app: thin wiring, no business logic, and the one Alembic migration history | package, migrations and the health and sign-in routes built; other routes _planned_ |
| `apps/web/` | the SvelteKit UI and Pack Studio ([frontend](frontend.md)) | the UI built, developed by Pranay, the frontend owner: sign-in on the server, every other screen on stand-in data; Pack Studio _planned_ |
| `core/<package>/` | sector-neutral Python packages, all uv workspace members | `common`, `db`, `identity`, `jobs`, `ledger`, `live`, `packs` and `storage` built; `knowledge` holds its tables so far; `models` holds the model gateway's types, errors, server-kind detection, model list and health question, answer readers, refusal classing, client for the model server, server profiles and chat requests and answers, model lists and embeddings over the OpenAI-compatible API and Ollama's own, a chat's whole and streamed answers and embeddings of texts, with their time limits, cap and `model.call` entry so far |
| `packs/sector/<pack-id>/`, `packs/cross/<pack-id>/` | one industry or one department each | _planned_ |
| `skills/<skill-name>/` | 4CE's built-in skills | _planned_ |
| `tests/` | tests that cross package boundaries: `integration/`, `e2e/`, `security/` | _planned_ |
| `evals/` | the eval harness; golden data lives in each pack | _planned_ |
| `deploy/` | `compose/`, `config/<service>/` and `third-party/<component>/` ([bundled services](services.md)); `licences/`, the licence texts that ship with the program because a Python package's wheel leaves them out ([licences](licences.md)); `pdf-helper/`, the [PyMuPDF reader](knowledge.md#pdfs), a program with its own lock outside the workspace, which ruff checks and pyright and `just test` don't reach; `installer/` and `systemd/` later | partly built |
| `docs/` | the knowledge base and Obsidian vault ([documentation rules](documentation.md)) | built |
| `tools/` | repository scripts, each run through a `just` command or a git hook | built |

**The root holds only** the folders above plus `.editorconfig`, `.env.example`, `.gitattributes`, `.gitignore`, `.gitleaksignore`, `.pre-commit-config.yaml`, `.python-version`, `justfile`, `pyproject.toml`, `uv.lock`, `AGENTS.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `LICENSE`, `README.md` and `SECURITY.md`. Anything else at the root fails the repo check.

### Core packages

Every `core/*` package (and `apps/server`) has the same shape:

```
core/rules/
├── pyproject.toml          name = "fource-rules"; its dependencies are declared here only
├── README.md               purpose, public API, owner, links to its ADRs
├── src/fource/rules/
│   ├── __init__.py         the public API, listed in __all__
│   ├── py.typed            marks the package as typed
│   ├── engine.py           one clear responsibility per module
│   └── _internal/          private helpers, never imported from another package
└── tests/
    ├── test_engine.py      one test file per module, same name
    └── fixtures/           small test data only
```

- **One namespace.** All Python lives under `fource` (`from fource.rules import evaluate`), because a Python name can't start with a digit.
- **Public API only.** Another package imports only what a package exports in its `__init__.py`.
- **Every package has a README and tests.** The repo check fails a package missing either.

### Boundaries

- `core/*` packages depend only on `common` and on other packages' public APIs.
- `core/*` never imports from `packs/*`; packs are loaded at run time.
- `packs/*` hold mostly data; any pack code depends only on the published Pack SDK.
- `apps/*` wire everything together and hold no business logic.
- `tools/` may import anything, and nothing imports `tools/`.

import-linter enforces these as contracts in `pyproject.toml` (`just imports`). Today: `common` imports no other 4CE package, and each core package's modules are imported only through its `__init__.py`. `just new-package` adds that public-API contract for every new package. A layers contract puts `fource.server` above `fource.knowledge` above `fource.storage`, `fource.models` and `fource.packs` (none importing another), all three above `fource.identity` above `fource.jobs` above `fource.live` above `fource.ledger` above `fource.db` above `fource.common`, so the core never imports the server. `fource.live` may not import the database, and only `fource.live` imports Redis (its forbidden-imports contract lists every other package). Likewise S3 is reached only through `fource.storage`: a forbidden-imports contract keeps boto3, botocore and s3transfer out of every other package (it lists the packages it checks, so a new package is added to it by hand). The HTTP client httpx is for `fource.models` alone, so model requests have one place to leave from: a forbidden-imports contract keeps httpx and httpcore out of every other package's direct imports (listed the same way). A forbidden-imports contract keeps the ledger verifier's modules (`chain`, `checkpoints`, `verify`) free of `fource.common`, `fource.db`, SQLAlchemy and pydantic; the packs rule arrives with the Pack SDK.

## Naming

| Thing | Convention | Example |
| --- | --- | --- |
| Folders | kebab-case (Python package folders inside `src/` are snake_case) | `finance-expenses/`, `third-party/` |
| Python modules | snake_case; a database migration is numbered | `fource/rules/engine.py`, `0001_create_orgs.py` |
| Python classes, functions | PascalCase, snake_case | `RulePack`, `evaluate_band()` |
| Svelte components | PascalCase (a component's test beside it: `Name.test.ts`; a test harness: `Name.test.svelte`) | `SignOffPanel.svelte` |
| SvelteKit route files | the framework's names | `+page.svelte`, `+layout.ts`, `+server.ts` |
| SvelteKit route parameter folders, under `apps/web/src/routes/` only | one identifier in brackets | `chat/[id]/`, `runs/[runId]/` |
| Web app config | `.prettierrc`, `.prettierignore` and `project.inlang/`, in `apps/web/` only | |
| TypeScript modules | kebab-case (the repo check has never accepted camelCase) | `trust-view.ts`, `theme.svelte.ts` |
| Pack ids and pack file names | kebab-case | `industrial-energy`, `sop-mec-014.json` |
| Ids inside packs | snake_case, namespaced by pack | `industrial-energy/seal_leak` |
| ADRs | `NNNN-kebab-title.md` | `0018-sector-neutral-core.md` |
| Tests | `test_<module>.py`; end-to-end tests by scenario; in `apps/web`, `<module>.test.ts` beside the code and browser tests in `e2e/` as `<scenario>.spec.ts` | `test_two_pack.py`, `sign-in.spec.ts` |
| Environment variables | `FOURCE_` prefix, upper snake case | `FOURCE_DATABASE_URL` |
| Branches | `<type>/<work-package-or-topic>` | `wp/RL-01-rule-engine-core` |

Other files are lower case. Upper-case names are limited to `README.md`, `CHANGELOG.md`, `AGENTS.md` and the third-party `LICENSE`, `NOTICE`, `VERSION` and `SOURCE` files, plus the root files above and the names GitHub requires in `.github/`.

**Banned in any file or folder name:** version or status words (`v2`, `final`, `new`, `old`, `backup`, `copy`, `temp`, `tmp`, `test2`), spaces, and dates. Dates are allowed only where the docs rules require them: `docs/log/`, `docs/history/` and `docs/assurance/`. Git keeps the history; file names don't.

## Where does it go?

| You're adding… | It goes in… |
| --- | --- |
| An API endpoint | `apps/server/src/fource/server/routes/<area>.py`, with the logic in the `core/` package that owns it |
| Business logic | The `core/` package that owns it. If no package owns it, write an ADR before writing code. |
| Anything specific to one industry or department | A pack under `packs/`, never `core/` |
| A UI page | `apps/web/src/routes/` |
| A reusable UI element | `apps/web/src/lib/ui/` |
| A feature component | `apps/web/src/lib/components/<area>/` |
| A rule, calculator, document kind, workflow or template | The matching folder of the pack it belongs to |
| A test of one package | That package's `tests/` |
| A test across packages | `tests/integration/`, `tests/e2e/` or `tests/security/` |
| Golden documents and answer keys | The pack's `evals/`, stored through Git LFS |
| A script the team runs | `tools/`, plus a `just` command that runs it |
| Configuration for a bundled service | `deploy/config/<service>/` |
| A decision | `docs/adr/` |
| A secret | Nowhere in the repo: a git-ignored `.env` locally, the installer's secret store on appliances |

## Never in the repo

- Secrets, keys, certificates and `.env` files. Only `.env.example` is committed.
- Model weights, and customer data of any kind, even anonymised.
- Build outputs (`node_modules/`, `.venv/`, `.svelte-kit/`, `build/`, `dist/`, `__pycache__/`) and generated artefacts (SBOMs, notices bundles, API clients, coverage reports, and `apps/web`'s generated icon and message modules and test results).
- Logs, caches, local databases and uploaded files.
- Obsidian per-person files: `.obsidian/workspace*.json`, caches, plugin state.
- Tool-specific agent instruction or configuration files. [`AGENTS.md`](../../AGENTS.md) files are the only agent instructions committed.
- Binaries over 1 MB outside Git LFS, Jupyter notebooks, commented-out code, and `TODO`s without an issue number (the repo check wants `TODO(#123)` in code).
- Personal scratch files. Exclude these in your own `.git/info/exclude`, not in the shared `.gitignore`.

## Working rules

### Where 4CE lives

- **The repository is [Yash3510/Multi-LLM-Agentic-Ai](https://github.com/Yash3510/Multi-LLM-Agentic-Ai), and `4ce-core` is the trunk.** It has its own history, shared with nothing else in the repository.
- **The other branches (`main`, `4ce`, `4ce-production`) are the earlier fork 4CE replaces.** They are never merged into `4ce-core`, and they are frozen at M1 ([ADR-0009](../adr/0009-own-core-and-clean-room.md)).
- **`4ce-core` should be the default branch on GitHub.** GitHub reads the Dependabot settings and the issue and pull request templates from the default branch only.
- **Git hooks are shared by every branch of a clone.** `just setup` installs them with `--allow-missing-config`, so they do nothing on the fork's branches, which have no hook configuration.

### Branches

- **`4ce-core` is always releasable** and protected: no direct or force pushes, linear history, required checks, signed commits only.
- **All work happens on short-lived branches off `4ce-core`:** `wp/<WP-id>-<short-title>`, `fix/<topic>`, `docs/<topic>`, `chore/<topic>`, `pack/<pack-id>-<topic>`.
- **`release/<x.y>` branches** exist only to patch a version installed at a customer; fixes land on `4ce-core` first.

### Commits

- **Commit after every finished step:** a failing test, the code that passes it, a refactor, a docs page, an ADR, the log entry, a review fix. Each is its own commit, under about 100 changed lines, and leaves the tree working.
- **Conventional Commits, scoped to the package or pack:** `feat(rules): add authority rule type`. The message says why, not just what.
- **Every commit counts on its author's profile:** a verified email on your own GitHub account, signed commits, and a `Co-authored-by:` trailer only for a teammate who genuinely paired.
- **Never padding:** no empty or whitespace-only commits, no change split artificially, no bots, nothing that breaks the build. The repo check rejects empty, whitespace-only and non-conventional commits (`uv run python tools/repo_check.py --commits <range>`).

### Pull requests

- **One work package or one fix per PR,** under about 400 changed lines plus tests. The title is a Conventional Commit.
- **To merge:** every check green, every touched folder's code owner approved, all conversations resolved. Trust-critical code (`core/policy`, `core/ledger`, `core/signoff`, `core/sandbox`, pack signing) needs two approvals.
- **Rebase and merge only, never squash,** so every commit lands on `4ce-core` with its author intact.
- **Push as you go:** push after every finished step and before stopping; open a draft PR after the first push.

### Checks

`just check` runs every check locally, exactly as CI does, except the PostgreSQL, Redis and MinIO tests and the pull request rules, which CI runs in jobs of their own ([below](#ci)). Before each commit, the git hooks (`.pre-commit-config.yaml`, installed by `just setup`) run the fast ones: ruff, the repo, neutrality and docs checks, and gitleaks on the staged changes; the commit-message hooks reject anything that isn't a Conventional Commit, and any message holding a sector term, a tool's name or attribution, or words about how the work was organised rather than what changed ([`tools/commit_words.py`](../../tools/commit_words.py), which keeps its word lists as digests; a teammate's `Co-authored-by` is fine).

| Check | Tool | State |
| --- | --- | --- |
| Python formatting and lint | ruff | built |
| Python types | pyright (strict for `core/` and `apps/`); a library that ships no types, and that pyright knows none for, has a stub of the calls made, in [`core/knowledge/stubs`](../../core/knowledge/stubs/pypdfium2.pyi) | built |
| Repo hygiene, and every pack's `pack.yaml`, read and checked [as the pack loader does it](packs.md#what-the-schema-cant-say) (`fource.packs`) | [`tools/repo_check.py`](../../tools/repo_check.py) | built |
| Sector neutrality | [`tools/neutrality_check.py`](../../tools/neutrality_check.py) | built |
| Commit message words | [`tools/commit_words.py`](../../tools/commit_words.py), a commit-msg hook | built |
| Tests | pytest; for `apps/web`, vitest (`just web-test`) and Playwright (`just web-e2e`) | built |
| Frontend formatting, lint and types | prettier, eslint, the design lint ([`tools/design-lint/check.mjs`](../../tools/design-lint/check.mjs)) and svelte-check (`just web-lint`) | built |
| Package boundaries | import-linter (`just imports`) | built |
| Licences, imports and SBOM | [`tools/licence_gate.py`](../../tools/licence_gate.py), [`tools/import_scan.py`](../../tools/import_scan.py) ([licences](licences.md)) | built |
| Third-party bundle | `tools/licence_gate.py --bundle` ([bundled services](services.md#the-third-party-bundle)) | built |
| Secrets | gitleaks: staged changes before each commit, the whole branch history in `just secrets`; one false finding on stand-in data is ignored by its fingerprint in `.gitleaksignore` ([ADR-0047](../adr/0047-ignore-one-gitleaks-finding-on-stand-in-data.md)) | built |
| Docs | [`tools/docs_check.py`](../../tools/docs_check.py) | built |

### CI

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs on every push to `4ce-core` and every pull request:

| Job | Runs |
| --- | --- |
| `just check` | `just setup`, Playwright's Chromium, then `just check`, on Linux, Windows and macOS |
| PostgreSQL tests | `just test-postgres` against the PostgreSQL 18.6 image compose uses |
| Redis tests | `just test-redis` against the Redis 8.10.2 image compose uses |
| MinIO tests | `just test-minio` against the [MinIO image](services.md#minio), built as compose builds it |
| pull request rules | Pull requests only: every commit and the title are Conventional Commits and no commit is empty or whitespace-only (`tools/repo_check.py --commits` and `--commit-msg`), then `tools/docs_check.py --base`, with `--allow-drift` when the PR carries `docs-unaffected` |

Editing a pull request's title or labels re-runs only the pull request rules.

### Commands

| Command | Does |
| --- | --- |
| `just setup` | Install Python through uv, sync every package from the lockfile (failing if it is out of date), install the web app from its lockfile (`npm ci`), create `.env` from `.env.example` with fresh secrets unless one exists, and install pre-commit and its git hooks |
| `just sync` | Start of every session: fast-forward `4ce-core` from GitHub and list the docs pages changed since your last sync. It never overwrites local commits. |
| `just test` | Every test except the PostgreSQL-only, Redis-only, MinIO-only and model-server ones |
| `just test-postgres` | The PostgreSQL-only tests; run `just services` first |
| `just test-redis` | The Redis-only tests; needs `FOURCE_TEST_REDIS_URL`, CI's Redis job |
| `just test-minio` | The MinIO-only tests (the `minio` marker); needs `FOURCE_TEST_S3_ENDPOINT`, `FOURCE_TEST_S3_ACCESS_KEY` and `FOURCE_TEST_S3_SECRET_KEY` naming a MinIO they may write to (a missing variable fails the tests, never skips them), which is what CI's MinIO job starts from the image [compose](services.md#minio) uses |
| `just test-modelserver [pytest arguments]` | The model gateway against a real model server (the `modelserver` marker), by hand only: never in `just check` or CI ([live tests](models.md#live-tests)) |
| `just lint` | Python formatting, lint and types |
| `just repo-check` | The repo check |
| `just imports` | The package-boundary contracts |
| `just neutrality` | The neutrality check |
| `just licences` | The SBOM, licence gate, import scan and third-party bundle check |
| `just pdf-helper` | Install the PyMuPDF reader, a program of its own (AGPL-3.0), into `deploy/pdf-helper/.venv` from its own lock |
| `just pdf-helper-test` | The helper's tests, in its own environment; not part of `just check` or CI |
| `just secrets` | gitleaks over the branch's whole history |
| `just dev` | Bring the database up to date and run the server with live reload (SQLite unless `.env` says PostgreSQL). Behind a proxy, run `fource-server serve --forwarded-allow-ips <proxy address>` instead ([API](api.md#running-it)); the proxy must set `X-Forwarded-For`, and the list is never `*`, `0.0.0.0/0` or `::/0` |
| `just models` | The model server's kind and the models it serves (`FOURCE_MODEL_SERVER_URL`; [API](api.md#running-it)) |
| `just migrate` | Bring the database schema up to date |
| `just setup-code` | Print the setup code a browser needs to make the first account, while the server has none |
| `just create-user <email> --role <role>` | Add a user; asks for the password |
| `just approve-user <email> --role <role>` | Set an account's roles: approve a sign-up, or change anyone's. `just` passes arguments on unquoted, so a role of two words needs a second pair of quotes here and in `create-user`: `--role "'Skill Approver'"` |
| `just worker` | Run queued jobs; `--once` for the due ones |
| `just ledger <keygen\|checkpoint\|verify>` | Create the ledger signing key, sign the chain head, or check the chain ([ledger](ledger.md)) |
| `just services` | Start the bundled services on localhost and wait until they are healthy |
| `just down` | Stop the bundled services, keeping their data |
| `just docs` | The docs check; add `--base origin/4ce-core` for the PR rules |
| `just new-package <name>` | Scaffold `core/<name>/` from the package template and install it |
| `just new-pack <sector\|cross> <id>` | Scaffold a pack with a valid `pack.yaml` (risk tier 3 until lowered on purpose) |
| `just new-doc <type> <name>` | Create a docs page or work-log entry from its template (`just new-doc log <branch-name>`) |
| `just web-install` | The web app (Node 24): install from its lockfile (`npm ci`), as `just setup` does |
| `just web-format` | The web app: rewrite its files in prettier's format |
| `just web-lint` | The web app: prettier and eslint, the design lint, then svelte-check for types |
| `just web-test` | The web app's unit tests (vitest), plus the icon generator's and the design lint's |
| `just web-e2e` | The web app's browser tests (Playwright): a demo build, and sign-in against a throwaway server; run `npx --prefix apps/web playwright install chromium` once first |
| `just web-dev` | Run the web app with live reload on http://localhost:5173, sending `/api` to the server `just dev` runs |
| `just check` | Every check, as CI's `just check` job runs it |

### Dependencies: uv for everything Python

uv installs Python, creates environments, adds packages, locks and runs. pip is never used, and nothing in the repo tells anyone to run it.

| Task | Command |
| --- | --- |
| Install the right Python version | `uv python install` (reads `.python-version`) |
| Set up or refresh everything | `uv sync --all-packages` (`just setup` does this) |
| Add a dependency to a package | `uv add --package fource-rules pint` |
| Add a development-only tool | `uv add --dev pytest` |
| Update one dependency | `uv lock --upgrade-package pint` |
| Run anything in the project environment | `uv run pytest` |
| Install in CI | `uv sync --all-packages --locked`, which fails on an out-of-date `uv.lock` (the pull request rules job uses `--frozen`) |
| Install in images | `uv sync --frozen` |

- `pyproject.toml` declares dependencies and the one `uv.lock` pins them. No `requirements.txt`, `setup.py`, `Pipfile` or `poetry.lock`.
- A new dependency is named in its PR with its licence.
- Dependabot opens weekly grouped update PRs for the uv packages and the GitHub Actions (not npm yet) against `4ce-core`, titled `chore(deps): …`. They pass every check like any other PR; the person reviewing one adds its work-log entry (`just new-doc log <branch-name>`) before merging.
- The frontend uses npm with its committed `package-lock.json`.

### Line endings, editors and large files

- `.gitattributes` forces LF line endings and routes PDF, PNG, JPG, XLSX, DOCX and PPTX files through Git LFS.
- `.editorconfig` sets 4-space indents for Python and the justfile and 2 for everything else, a final newline, and trimmed trailing whitespace except in Markdown, where two trailing spaces are a line break.
- Anything over 1 MB that isn't in LFS fails the repo check.
- The first LFS files are the pitch demo's reference images (`apps/web/snapshots/`, 2026-12-16). A clone needs Git LFS to get them: install it, run `git lfs install --local` once, then `git lfs pull`. CI's checkouts don't fetch LFS files, and `just check` doesn't run the snapshot set.

## Decisions

[ADR-0029](../adr/0029-repository-layout-and-working-rules.md) (layout and working rules) and [ADR-0032](../adr/0032-agent-instructions.md) (agent instructions).
