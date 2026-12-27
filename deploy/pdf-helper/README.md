# fource-pdf-helper

The second PDF reader of 4CE's ingest: PyMuPDF, in a program of its own ([ADR-0024](../../docs/adr/0024-pdf-readers.md)). 4CE runs it as a child process and imports nothing of it.

- **Licence:** AGPL-3.0-or-later ([LICENSE](LICENSE)). PyMuPDF and MuPDF are used under AGPL-3.0, with no commercial licence ([NOTICE](NOTICE)); their source is named in [SOURCE](SOURCE). LICENSE, NOTICE and SOURCE ship with the program.
- **Outside the uv workspace:** it has its own `pyproject.toml`, `uv.lock` and environment. Nothing in `core/`, `apps/` or `packs/` may import PyMuPDF.
- **Contract:** one JSON request on stdin; `result.json` in the request's `out` folder and exit 0, or why the file can't be read there and exit 3 ([schema](../../core/knowledge/src/fource/knowledge/pdf-pages.schema.json)).
- **Limits:** on Linux it caps its own memory (2 GiB) and CPU time before it opens the file. The deadline is its parent's.

## Install

```sh
just pdf-helper        # uv sync --locked --directory deploy/pdf-helper
just pdf-helper-test   # its tests; neither is part of just check
```

Then set `FOURCE_KNOWLEDGE_PDF_HELPER` to `deploy/pdf-helper/.venv/bin/fource-pdf-helper` (on Windows `deploy\pdf-helper\.venv\Scripts\fource-pdf-helper.exe`), by its full path.

### A server with no network

On a connected build machine of the same operating system and CPU:

1. `UV_CACHE_DIR=<bundle>/uv-cache uv sync --locked --no-dev --directory deploy/pdf-helper`
2. Ship the cache, this folder, uv and a Python 3.12.
3. On the server, run the same command with `UV_OFFLINE=1`, which installs only from the cache and checks every file against the lock's hashes.
