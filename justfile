# Every command the team runs. Recipes stay one-line calls to uv (or npm, for apps/web) so they
# behave the same on Windows, macOS and Linux; anything with logic lives in tools/.

set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

# List the recipes
default:
    @just --list

# Install Python through uv, sync every package, install the web app, create .env, and install the git hooks
setup:
    uv python install
    uv sync --all-packages --locked
    npm --prefix apps/web ci
    uv run python tools/dev/env.py
    uv tool install pre-commit==4.6.2
    pre-commit install --install-hooks --allow-missing-config

# Start of every session: fast-forward 4ce-core from GitHub and list the docs that changed
sync:
    uv run python tools/sync.py

# Every test except the PostgreSQL-only, Redis-only, MinIO-only and model-server ones
test:
    uv run pytest -m "not postgres and not redis and not minio and not modelserver"

# The PostgreSQL-only tests; run just services first
test-postgres:
    uv run pytest -m postgres

# The Redis-only tests: FOURCE_TEST_REDIS_URL must name a Redis 8 server they may write to (CI's)
test-redis:
    uv run pytest -m redis

# The MinIO-only tests: FOURCE_TEST_S3_ENDPOINT, _ACCESS_KEY and _SECRET_KEY must name a MinIO they may write to (CI's)
test-minio:
    uv run pytest -m minio

# The gateway against a real model server, by hand only: just test-modelserver -k chat (docs/architecture/models.md)
test-modelserver *args:
    uv run pytest core/models -m modelserver {{args}}

# Formatting, lint and types
lint:
    uv run ruff format --check .
    uv run ruff check .
    uv run pyright

# Layout, naming, package and dependency-file rules (§6.4, §6.5)
repo-check:
    uv run python tools/repo_check.py

# No sector vocabulary in core/ or apps/ (§9)
neutrality:
    uv run python tools/neutrality_check.py

# Frontmatter, links, orphans, names, state and history of docs/ (§6.6)
docs *args:
    uv run python tools/docs_check.py {{args}}

# Scaffold a core package from the template
new-package name:
    uv run python tools/scaffold.py package {{name}}
    uv sync --all-packages

# Scaffold a pack: just new-pack <sector|cross> <id>
new-pack kind id:
    uv run python tools/scaffold.py pack {{kind}} {{id}}

# Create a docs page or work-log entry from its template
new-doc type name:
    uv run python tools/scaffold.py doc {{type}} {{name}}

# Package boundaries: only public APIs cross packages (§6.4)
imports:
    uv run lint-imports

# SBOM, licence gate and import scan (§2.5); the SBOM lands in build/sbom/
licences:
    uv run python tools/sbom.py
    uv run python tools/licence_gate.py build/sbom/python.cdx.json
    uv run python tools/import_scan.py build/sbom/python.cdx.json
    uv run python tools/licence_gate.py --bundle

# The PyMuPDF reader, a program of its own (AGPL-3.0) outside the workspace; not part of check
pdf-helper:
    uv sync --locked --directory deploy/pdf-helper

# The PDF helper's own tests, in its own environment
pdf-helper-test:
    uv run --locked --directory deploy/pdf-helper pytest

# Run the server with live reload, after bringing the database up to date (SQLite by default)
dev:
    uv run fource-server migrate
    uv run fource-server serve --reload

# Run queued jobs until stopped; just worker --once runs the due ones and exits
worker *args:
    uv run fource-server worker {{args}}

# The model server's kind and the models it serves (FOURCE_MODEL_SERVER_URL)
models:
    uv run fource-server models

# Bring the database schema up to date
migrate:
    uv run fource-server migrate

# just passes arguments on unquoted, so a role of two words needs a second pair of quotes:
# --role "'Skill Approver'".

# Add a user, e.g. just create-user you@example.com --role Admin (asks for a password)
create-user *args:
    uv run fource-server create-user {{args}}

# Set an account's roles, e.g. just approve-user person@example.com --role Author (approves a sign-up)
approve-user *args:
    uv run fource-server approve-user {{args}}

# The setup code a browser enters to make the first account, while the server has none
setup-code:
    uv run fource-server setup-code

# The evidence ledger: just ledger keygen | checkpoint | verify (docs/architecture/ledger.md)
ledger *args:
    uv run fource-server ledger {{args}}

# Start the bundled services on localhost and wait until they are healthy (needs .env)
services:
    docker compose --env-file .env -f deploy/compose/core.yml -f deploy/compose/dev.yml up --detach --build --wait

# Stop the bundled services; their data volumes are kept
down:
    docker compose --env-file .env -f deploy/compose/core.yml -f deploy/compose/dev.yml down

# No secrets anywhere in the branch's history (gitleaks)
secrets:
    pre-commit run gitleaks-history --hook-stage manual --all-files

# The web app (Node 24): install from the lockfile, as setup does
web-install:
    npm --prefix apps/web ci

# The web app: rewrite its files in prettier's format
web-format:
    npm --prefix apps/web run format

# The web app: prettier and eslint, the design lint, then svelte-check for types
web-lint:
    npm --prefix apps/web run lint
    npm --prefix apps/web run lint:design
    npm --prefix apps/web run check

# The web app's unit tests (vitest), plus the icon generator's and the design lint's
web-test:
    npm --prefix apps/web test
    npm --prefix apps/web exec -- vitest run --root . --dir tools

# The web app's browser tests (Playwright) against its production build; run npx playwright install once first
web-e2e:
    npm --prefix apps/web run e2e

# Run the web app with live reload on http://localhost:5173
web-dev:
    npm --prefix apps/web run dev

# Every CI check, locally, exactly as CI runs it
check: lint imports repo-check neutrality docs licences secrets test web-lint web-test web-e2e
