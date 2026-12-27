# fource-common

Shared building blocks that every 4CE core package may depend on. It depends on no other 4CE package.

**Owner:** R1

## Public API

| Name | What it is |
| --- | --- |
| `Settings` | 4CE's typed configuration, read from `FOURCE_*` environment variables or a local `.env` file. Credentials are `SecretStr`, so they never appear in logs. Missing or invalid values fail at start-up. `FOURCE_SECRET_KEY` (at least 32 characters) is required; everything else has a default, so the server starts on SQLite with no other setup. `FOURCE_LEDGER_KEY_FILE` is the ledger's signing key (default `<FOURCE_DATA_DIR>/ledger/signing-key.pem`). `FOURCE_LEDGER_CHECKPOINT_MINUTES` turns on scheduled checkpoints, every so many minutes, from 1 to 525600 (a year; unset: off). `FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE` (30) caps sign-ins per client address per minute. `FOURCE_SIGNUP` is `approval` (the default: anyone may ask for an account, and an admin approves it) or `off`. `FOURCE_STORAGE` is `local` (files under `<FOURCE_DATA_DIR>/files`, the default) or `s3` (needs `FOURCE_S3_ENDPOINT`, `FOURCE_S3_ACCESS_KEY` and `FOURCE_S3_SECRET_KEY`; `FOURCE_S3_BUCKET` `fource`, `FOURCE_S3_REGION` `us-east-1`); `FOURCE_STORAGE_MAX_FILE_MB` (512) caps one file. `FOURCE_KNOWLEDGE_MAX_FILE_MB` (50) caps one document in a [collection](../knowledge/README.md); it may not be set above the store's cap or, with the scanner on, above `FOURCE_CLAMAV_MAX_MB`, and unset it follows the smallest. `FOURCE_KNOWLEDGE_MAX_PAGES` (2000, from 1 to 100000) caps one document's pages, and `FOURCE_KNOWLEDGE_PARSE_SECONDS` (600, from 10 to 3600) the time reading it may take. `FOURCE_KNOWLEDGE_PDF_READER` is `pypdfium2` (the default) or `pymupdf`; `FOURCE_KNOWLEDGE_PDF_HELPER` (unset) is the file of PyMuPDF's program, which `pymupdf` needs and which, when set, makes PyMuPDF pypdfium2's fallback. `FOURCE_KNOWLEDGE_OCR_MODEL` (unset) is the vision model that reads pages with no text, 1 to 200 printable characters; `FOURCE_KNOWLEDGE_OCR_MAX_PAGES` (200, from 0 to 100000; 0 is no cap) caps how many pages of one document it reads, `FOURCE_KNOWLEDGE_OCR_PAGE_SECONDS` (120, from 10 to 600) one page's call, and `FOURCE_KNOWLEDGE_OCR_IMAGE_PX` (1600, from 256 to 2048) the longer side of a page's picture. `FOURCE_KNOWLEDGE_SCANNER` is `clamav` (the default) or `none` (documents are not scanned); `FOURCE_CLAMAV_HOST` (`localhost`) and `FOURCE_CLAMAV_PORT` (3310) say where clamd listens, `FOURCE_CLAMAV_TIMEOUT_SECONDS` (120, from 90 to 3600) limits one scan, and `FOURCE_CLAMAV_MAX_MB` (100) is the largest file clamd is set to take. The endpoint is checked at start-up and never echoed. `FOURCE_MODEL_SERVER_URL` (unset: off), `FOURCE_MODEL_SERVER_API_KEY`, `FOURCE_MODEL_TIMEOUT_SECONDS` (300), `FOURCE_MODEL_SERVER_KIND` (`auto`: detected on first use) and `FOURCE_MODEL_CONCURRENCY` (4 requests in flight per process) configure the model server; the URL and the key are checked at start-up and never echoed. Only the [model gateway](../models/README.md) reads these five; the server builds one for its health check and its `models` command, and the worker one for OCR. |
| `new_id()` | A new UUIDv7. Ids made in one process sort in creation order; ids from different processes sort by millisecond. |
| `now()`, `set_clock()` | The current time, aware and in UTC; tests replace the clock with `set_clock(fn)` and restore it with `set_clock(None)`. |
| `FourceError` | The base of every error a person or client can act on: a stable `code`, an HTTP `status` and a `message`. |

```python
from fource.common import Settings

settings = Settings()
settings.offline  # True unless FOURCE_OFFLINE says otherwise
```

Every setting, with a safe placeholder, is listed in [`.env.example`](../../.env.example).

## Tests

```
uv run pytest core/common
```
