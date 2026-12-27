---
title: Knowledge
type: architecture
status: active
owner: R1
updated: 2026-12-26
covers:
  - core/knowledge/
tags: [4ce, architecture, knowledge, storage]
---

# Knowledge

How 4CE keeps collections of documents and what reading them leaves behind. The code is [`core/knowledge`](../../core/knowledge/README.md), which sits below the server and above [file storage](storage.md) and the [model gateway](models.md). It is WP-KN-01, built one step at a time; so far collections can be created, listed and viewed, text files, PDFs and Office files can be uploaded to one, and the worker [scans and reads](#ingest) them, pages with no text by [OCR](#ocr). A failed document can be [retried](#retry-and-removal), and any document removed.

## Public interface

| Name | What it is |
| --- | --- |
| `Collection`, `Document`, `DocumentPage` | The three tables below |
| `create_collection`, `get_collection`, `collection_summary`, `list_collections` | [Collections](#collections), in the caller's organisation session |
| `CollectionSummary` | A collection with its owner's name, its parsed documents, those still being read and the latest reading |
| `add_document`, `Added` | [Adding a document](#adding-a-document), and whether the collection already held it |
| `get_document`, `retry_document`, `remove_document` | A collection's document that isn't removed, and [retry and removal](#retry-and-removal) |
| `list_documents`, `document_summary`, `DocumentSummary` | A document with its file's name and size, who added it and its state as shown: `failed` (`retries_exhausted`) when its job has failed for good; a list is newest first, without removed ones |
| `Kind`, `KindInfo`, `KINDS`, `kind_of`, `first_bytes_match`, `SNIFF_BYTES` | The kinds of file taken and how one is told |
| `file_name`, `file_too_large`, `FILE_NAME_LENGTH`, `INGEST` | A document's name and size refusals, and the ingest job's kind |
| `may_manage` | Whether a person may add to and remove from a collection |
| `ingest_handler`, `knowledge_jobs` | The worker's handler for [ingest](#ingest), and the handlers a worker needs for documents, by job kind |
| `Scanner`, `ClamdScanner`, `NoScanner`, `open_scanner`, `Scan` | [Malware scanning](#malware-scanning): the scanner `FOURCE_KNOWLEDGE_SCANNER` names, and what it said of a file |
| `ScanLimit`, `ScannerUnavailable` | The errors for a file that can't be scanned whole (`scan_limit`, 422) and for no verdict (`scanner_unavailable`, 503). Neither message holds what was found |
| `collection_name`, `collection_description` | The rules for both, giving the text as it is kept or `ValueError` |
| `CollectionNotFound`, `CollectionNameTaken`, `NotCollectionOwner`, `InvalidFileName`, `UnsupportedFileType` | The [errors](api.md#errors) a caller can act on |
| `DocumentNotFound`, `DocumentNotFailed`, `DocumentRefused`, `DuplicateDocument` | No such document (404), and why one can't be retried (409) |
| `Reader`, `Limits`, `Read`, `Rendered`, `Failed` | [Reading a document](#reading-a-document): what one file holds, or pictures of a PDF's pages, or the reason code and words for why not |
| `OcrSetup`, `OCR`, `ocr_model_problem` | The gateway and model [OCR](#ocr) reads pages with, the OCR job's kind, and why a model's id can't be used |
| `ReaderResult`, `Page`, `Block` | What reading gives |
| `PdfBackend`, `PDFIUM`, `pdf_backends` | A program that reads PDFs, pypdfium2's, and the ones the settings name, in the order they are tried |
| `run_child`, `ChildOutcome`, `Finished`, `ChildUnreadable`, `Crashed`, `TimedOut` | One reading child under a deadline, and how it ended |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, lowest first (master plan §7.5) |
| `DocumentState` | `scanning`, `parsing`, `parsed`, `failed` |
| `ReasonCode` | Why a document failed: `unreadable`, `timeout`, `page_limit`, `no_text`, `refused`, `scan_limit`, `no_ocr_model`, `ocr_refused`, `ocr_failed`, `ocr_too_large`, `ocr_cut`, `ocr_limit`, `retries_exhausted` |
| `ScanResult` | `clean`, `flagged`, `not_scanned`. A file that wasn't scanned is never shown as passed |
| `PageSource` | Where a page's text came from: `text` (read from the file), `pending` (no readable text, waiting for OCR), `ocr` |

## Collections

- **Any approved account creates one and owns it,** and every approved account reads all of its organisation's. The route's guard asks for the approval; the package takes the owner it is given ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)).
- **The owner or an Admin may manage it** (`may_manage`). There are no groups yet, and ownership can't be handed over.
- **A name** is 1 to 100 printable characters once trimmed, and unique in its organisation exactly as written. A description is up to 1,000, and may run over lines.
- **Creating takes the organisation's lock** ([database](database.md#organisation-sessions)), then looks for the name, then inserts, so of two calls with one name the second is told it is taken. A savepoint around the insert wouldn't do: on SQLite, one opened before any write is committed at its release, so a caller that rolled back would keep the collection.
- **It writes one entry,** `knowledge.collection.create`, with the collection's id and level, never its name ([ledger](ledger.md)).
- **The list is sorted in Python,** by name whatever its case, so SQLite and PostgreSQL agree.

## Adding a document

- **Kinds:** `.txt`, `.md`, `.csv`, `.pdf`, `.docx`, `.xlsx` and `.pptx`, told by the name's extension in any case. A PDF must start with `%PDF-` and an Office file with a zip's header; the text kinds' first 64 KiB must be UTF-8 with no NUL (`first_bytes_match`). An Office file behind a password isn't a zip, so the upload refuses it.
- **Size:** `FOURCE_KNOWLEDGE_MAX_FILE_MB`, 50 unless set, never above the [file store's cap](storage.md). Unset, it follows a smaller store.
- **One transaction,** the caller's: the file is [stored](storage.md), then the document is inserted as `scanning`, `knowledge.document.add` is written ([ledger](ledger.md)) and a `knowledge.ingest` [job](jobs.md) queued under `knowledge.ingest:<document>`. The worker takes it from there ([ingest](#ingest)). The bytes go first so that SQLite's write lock isn't held while they arrive.
- **The same content** (SHA-256) in the same collection is answered with the document already there; the new file is deleted and the entry says `duplicate`. Two uploads at once can both miss the look, so the insert runs in a savepoint: when the index `documents_live_content` refuses it, the winner is read and answered the same way.
- **A job that failed for good** leaves its document looking unfinished, since nothing is called when the attempts run out. Its row stays as it was left, so the list and the collection's counts read the job's state too and show the document `failed` (`retries_exhausted`). An upload of the same content writes that into the row and adds the file anew.

## Ingest

The `knowledge.ingest` job ([jobs](jobs.md#kinds)) takes a stored file to `parsed` or `failed`:

1. **A removed or finished document** is left alone: the job completes and records nothing.
2. **Copy and scan.** The file is copied out of the store, which checks its hash, into a temporary folder that goes when the attempt ends, and the copy is [scanned](#malware-scanning). A clean or unscanned file makes the document `parsing`, with the scan's result and the scanner's version; a flagged file, or one past the scanner's limits, goes straight to step 4 as `failed`.
3. **Read** the copy in a [child process](#reading-a-document).
4. **Record,** in the transaction that completes the job: the document's columns, its pages (any an earlier read left are replaced) and one `knowledge.document.parse` entry ([ledger](ledger.md)). The update of the document comes first and skips a removed one, so a removal wins. A PDF with pages that hold no text is not finished here: those pages are stored as `pending`, the document stays `parsing`, the first [OCR](#ocr) job is queued in the same transaction, and the job that reads the last page writes the entry.

Steps 1 to 3 use short sessions of their own, so SQLite's write lock isn't held through the scan and the read.

A page's text is its blocks' text, a blank line apart, and `text_sha256` is the hash of the pages' text joined the same way.

| What happens | The document | The job |
| --- | --- | --- |
| the file is read | `parsed` | done |
| the scanner flags it | `failed`, `refused`; the file is deleted | done |
| the file is past the scanner's limits | `failed`, `scan_limit` | done |
| it can't be read, takes too long or has too many pages | `failed`, `unreadable`, `timeout` or `page_limit` | done |
| no page has any text | `failed`, `no_text` | done |
| pages have no text and no model can read them, or more pages than the cap | `failed`, `no_ocr_model` or `ocr_limit`, before any call | done |
| pages have no text and a model can read them | stays `parsing` | done, and an OCR job queued |
| the scanner or the file store can't answer | stays `scanning` or `parsing` | tried again, up to 5 attempts |

A flagged file's bytes are unreadable as soon as the job commits, and the `storage.erase` job it queues erases them ([file storage](storage.md#writing-reading-deleting)). The signature's name is kept in `documents.scan_signature`, for an administrator, and is in no ledger entry, reason, job error or answer of the API.

## OCR

A page of a PDF with no readable text is read by a vision model through the [model gateway](models.md), in `knowledge.ocr` [jobs](jobs.md#kinds) ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)).

- **Setup:** `FOURCE_KNOWLEDGE_OCR_MODEL` names the model on the server `FOURCE_MODEL_SERVER_URL` points at. Unset, or with the gateway off, a document with such a page fails with `no_ocr_model`, and can be [retried](#retry-and-removal) once a model is set and the worker restarted. An id the gateway wouldn't take, such as a file path, stops the worker at start.
- **The cap:** at most `FOURCE_KNOWLEDGE_OCR_MAX_PAGES` (200) pages of one document are read this way. A document with more fails with `ocr_limit` before any call. An administrator can raise the cap, or remove it with `0`, restart the worker and [retry](#retry-and-removal) the document.
- **Batches:** one job renders up to 5 pending pages in the [child process](#reading-a-document), each a PNG of at most `FOURCE_KNOWLEDGE_OCR_IMAGE_PX` (1600) on its longer side, and sends them one at a time, asking for at most 4,096 tokens a page. With pages left it queues the next job (key `knowledge.ocr:<document>:<first pending page>`) and points the document at it. A job the document doesn't point at, or for a removed or finished document, does nothing.
- **One page, one transaction:** the `model.call` entry and the page's text commit together, so every call that answers has its page or, for a cut answer, its entry, whatever happens after, and a retried job never asks for a page already read. A call with no answer has no entry.
- **A page read** has source `ocr` and one block: kind `ocr`, the text, the whole page as its box, the model and the prompt's version. The prompt is a constant in the code with a version (`OCR_PROMPT_VERSION`). An empty answer leaves the page with no text. When the last page is read the document is `parsed`, or `failed` with `no_text`, with `ocr_pages`, `ocr_model` and the parse entry.
- **Time:** each call has `FOURCE_KNOWLEDGE_OCR_PAGE_SECONDS` (120); rendering has the read's deadline.

| What happens at a page | The document | The job |
| --- | --- | --- |
| the gateway is off (asked before any call) | `failed`, `no_ocr_model` | done |
| the server is unreachable, busy or loading, or refuses the key | stays `parsing` | tried again |
| the model takes too long (`ModelTimeout`, or past the page's time) | stays `parsing` | tried again |
| the model isn't served or can't read images (`ModelUnsupported`) | `failed`, `ocr_refused` | done |
| the server answers with an error (`ModelFailed`) | `failed`, `ocr_failed` | done |
| the picture doesn't fit the model's context (`ModelContextExceeded`) | `failed`, `ocr_too_large` | done |
| the answer is cut at its length limit | `failed`, `ocr_cut`; the cut text is not kept | done |
| the page can't be rendered | `failed`, `unreadable` or `timeout` | done |

Pages read before a failure keep their text.

## Retry and removal

Both are for the collection's owner or an Admin. The [routes](api.md#collections) check that (`may_manage`) and that the document is in the collection in their path (`get_document`). Each is one transaction, the caller's.

- **Retry** (`retry_document`) takes a failed document, one whose job failed for good included. It goes back to `scanning` with the reason and all the last reading left in its row cleared, its pages deleted, one `knowledge.document.retry` entry naming the failure retried, and a new `knowledge.ingest` job under the same key. Pages a model had read are read again. The job's actor is the person who retried, so its model calls and parse entry are theirs.
- **It refuses** a document that didn't fail (`DocumentNotFailed`), one the scan refused, whose file is gone (`DocumentRefused`), and one whose content the collection now holds in another document, which the index `documents_live_content` turns away inside a savepoint (`DuplicateDocument`).
- **Two retries at once** record one: a write that changes nothing comes first and locks the row, so the second finds the document `scanning`.
- **Removal** (`remove_document`) takes a document in any state. The row is marked (`removed_at`, `removed_by`), its pages are deleted, its file is deleted (unreadable at once, erased by the worker's `storage.erase` job) and `knowledge.document.remove` is written. A refused file was deleted by ingest already.
- **A job still running** for a removed document records nothing on it, because its last write skips a removed row. An OCR job part way through a batch still sends the rest of the batch to the model, and each answered call keeps its `model.call` entry.

## Malware scanning

`Scanner` has two forms. `ClamdScanner` (the default, `FOURCE_KNOWLEDGE_SCANNER=clamav`) speaks to a clamd over TCP with a client of 4CE's own, so it needs no package. `NoScanner` (`none`, for development without one) records a file as `not_scanned`, which never counts as passed (master plan §6.1).

- **One command a connection:** `zVERSION` for the engine and signature database, then `zINSTREAM`, which takes the file as frames of 64 KiB, each after its 4-byte length, ended by an empty frame. `zPING` answers health.
- **Limits:** 5 s to connect; `FOURCE_CLAMAV_TIMEOUT_SECONDS` (120) for the version and the scan together; an answer of at most 4 KiB; 2 s for a ping. A document may not be above `FOURCE_CLAMAV_MAX_MB` (100), which has to match clamd's `StreamMaxLength`.
- **The answer is read while the file goes out,** because clamd refuses a file part way through and hangs up, and a write that failed first would lose its reason.
- **A host with several addresses** has the next one tried after 0.25 s: on Windows `localhost` is `::1` first, which takes 2 s to refuse.

| clamd's answer | What `scan` gives |
| --- | --- |
| `stream: OK` | `clean` |
| `stream: <signature> FOUND` | `flagged`, with the signature's name |
| `stream: Heuristics.Limits.Exceeded… FOUND`, or `INSTREAM size limit exceeded. ERROR` | `ScanLimit`: too large or too deeply nested to scan whole, and a partly scanned file never passes |
| any other answer, one with no end in 4 KiB, a refused or lost connection, silence past the timeout | `ScannerUnavailable` |

A file that can't be opened is no answer of clamd's: `scan` raises the `OSError` itself, before anything is sent.

`just services` also starts a clamd, on `127.0.0.1:3310` ([bundled services](services.md#clamav); not yet run), which the default settings reach. Its limits are in [`clamd.conf`](../../deploy/config/clamav/clamd.conf): it takes up to 100 MiB, and a file it can't scan whole, because it unpacks past a limit or takes over 60 s, is one `scan` raises `ScanLimit` for. With no clamd at `FOURCE_CLAMAV_HOST` and `FOURCE_CLAMAV_PORT`, health reports the scanner `unavailable` ([API](api.md#endpoints)).

## Reading a document

`Reader.read(path, kind, out)` reads one file in a child process, `python -I -m fource.knowledge.reader`, because the file is untrusted, a parser can crash or never return, and a thread can't be stopped ([ADR-0049](../adr/0049-ingest-and-malware-scanning.md)). One JSON request goes in on stdin, and the child leaves `result.json` in `out`, an empty folder of the caller's.

- **Pages of blocks.** A block is a paragraph, a heading, a row or OCR text, with its box on the page where there are pages. The result names the reader and its version.
- **Text files** are one page with no size. `.txt` is its paragraphs; `.md` too, with `#` headings as heading blocks outside fenced code; each `.csv` row with something in it is a block, its cells apart by tabs. The whole file must be UTF-8 with no NUL, not only the head the upload looked at.
- **PDFs** are read [page by page](#pdfs), each line a block, and [Office files](#office-files) by their own libraries.
- **Limits:** `FOURCE_KNOWLEDGE_PARSE_SECONDS` (600) for the whole read, `FOURCE_KNOWLEDGE_MAX_PAGES` (2000), and 256 MiB for the answer. On Linux the child also limits itself to 2 GiB of address space and that many seconds of CPU before it opens the file.
- **A child past its time is killed,** on POSIX with every process it started; on Windows only the child itself, which is good enough for development.
- **The answer is checked** against the contract (`contract.py`): page numbers rising and at most 100,001 (one past the highest page cap, so a reader can say there are more), sizes not negative, no NUL in a block's text or in the reader's name or version, each of those two at most 64 characters, and no image except when rendering, then a bare file name. The child's output is discarded, since it can quote the document.

| The child | `Reader.read` gives |
| --- | --- |
| answers | `Read`, or `Failed` with `page_limit` |
| says it can't read the file (exit 3) | `Failed` with `unreadable` and its reason |
| dies, leaves no answer or one outside the contract | `Failed` with `unreadable` |
| runs past the deadline | `Failed` with `timeout` |

### PDFs

pypdfium2 (PDFium) reads them inside the same child ([ADR-0024](../adr/0024-pdf-readers.md)).

- **A block is a line of text,** in the order PDFium gives, with `bbox` as left, top, right and bottom in points from the top left of the page as it is shown (turned and cropped as the file says). The page's size is the shown one. A word PDFium finds broken by a hyphen at a line's end is one line, the hyphen kept.
- **A page with no line of text** is `textless`, and is read by [OCR](#ocr).
- **Rendering** is the contract's second mode: `Reader.render` gives 1 to 5 pages as PNGs, drawn by PDFium and saved with Pillow. The answer has to give the pages asked for and no others, each naming a PNG that is there, in the folder and at most 20 MiB, or the next reader is tried.
- **A broken file or one behind a password** is `unreadable`. One page past the cap is read, which is enough for `page_limit`.
- **A second reader** can stand in. `FOURCE_KNOWLEDGE_PDF_READER` names the one tried first (`pypdfium2` unless set), and `FOURCE_KNOWLEDGE_PDF_HELPER` the file of PyMuPDF's program, which is started in pypdfium2's place or after it. The next reader is tried when one says it can't read the file, crashes or answers outside the contract, within what is left of the one deadline; a timeout or the page cap tries no other. Unset, there is one reader.
- **PyMuPDF's program** is [`deploy/pdf-helper/`](../../deploy/pdf-helper/README.md), under AGPL-3.0 and kept apart from 4CE. `just pdf-helper` installs it into an environment of its own; `FOURCE_KNOWLEDGE_PDF_HELPER` then names, by its full path, `deploy/pdf-helper/.venv/bin/fource-pdf-helper` on Linux and macOS or `deploy\pdf-helper\.venv\Scripts\fource-pdf-helper.exe` on Windows. Its blocks are lines too, in MuPDF's order, and it doesn't join a word broken by a hyphen.
- **The contract** a reading program answers to is [`pdf-pages.schema.json`](../../core/knowledge/src/fource/knowledge/pdf-pages.schema.json): the requests to read and to render on stdin, `result.json` or `unreadable` in `out`, and the exit codes.

### Office files

python-docx, openpyxl and python-pptx read them inside the same child, and the result names the one used and its version. Their pages have no size and their blocks no box, and no page is `textless`, since pictures are not read.

| File | Pages | Blocks |
| --- | --- | --- |
| `.docx` | one | paragraphs, those in a Title or Heading style as headings, and table rows, in the body's order; what content controls and tracked insertions hold is read, tracked deletions are not. Headers, footers, footnotes, comments, text boxes and the numbers Word puts before list items are left out |
| `.xlsx` | one per sheet, hidden ones too | each row with something in it; a formula gives the value saved with it, so one saved without a value is empty. Chart sheets are left out |
| `.pptx` | one per slide, hidden ones too | the title as a heading, the other text frames and table rows, those in groups too. Notes, charts and SmartArt are left out |

- **A row** is its cells apart by tabs. A Word table's merged cell is given once across, and a table inside a cell is folded into that cell.
- **A zip is checked before a library opens it:** one whose directory lists more than 10,000 parts, or more than 512 MiB unpacked, is `unreadable`.
- **A file that opens badly** is `unreadable`, "couldn't be read as" a Word, an Excel or a PowerPoint file.

## Tables

All three belong to one organisation and are under its [row-level security](database.md#row-level-security) (migration `0011`). Sessions, [organisation scoping](database.md#organisation-sessions) and commits are the caller's.

| Table | One row is | Holds |
| --- | --- | --- |
| `collections` | a named set of documents | name (unique in its organisation), description, owner (its creator), classification (`INTERNAL` unless set) |
| `documents` | one file in a collection | the stored file, its kind and SHA-256, its own classification (optional), state and why it failed, the scan's result, the reader and its version, page counts, the OCR model, the text's SHA-256, its job, who added and removed it and when |
| `document_pages` | one page of a document as read | number, size, source, text, and the text in positioned blocks (JSON), which chunking and provenance need |

- **Never deleted:** collections and documents, because [ledger](ledger.md) entries name them by id. The app role has no `DELETE` on them, and on SQLite, which has no roles, the triggers `collections_no_delete` and `documents_no_delete` refuse one. [Removing](#retry-and-removal) a document marks its row (`removed_at`) and deletes its pages.
- **One live document per content.** The partial unique index `documents_live_content` allows one document with a given SHA-256 in a collection while it is neither removed nor `failed`. It has to be the database that refuses a second one: a [job key](jobs.md) only stops two unfinished jobs, and every upload is stored as a file of its own.
- **Classification is stored, not enforced.** A collection has a level and a document may set its own; where both are set the higher is meant to apply (master plan §7.5). Nothing enforces either yet; the collection routes return a collection's level.
- **A foreign key doesn't check the organisation.** `add_document` refuses a collection of another organisation than the session's, and the route finds the collection in that session first, as [file storage](storage.md#keys-records-and-the-ledger) finds a file.

## What is not built yet

Chunking, embedding and indexing are WP-KN-02.

## Decisions

[ADR-0049](../adr/0049-ingest-and-malware-scanning.md) (ingest, collections and who may change one, the scanner, OCR, the ledger types; accepted), [ADR-0024](../adr/0024-pdf-readers.md) (the PDF readers and their licences; accepted), [ADR-0050](../adr/0050-licences-inside-lxml-and-pillow.md) (the licences inside the Office readers' wheels; accepted) and [ADR-0044](../adr/0044-file-storage-behind-one-interface.md) (the stored files a document points at).

## Acceptance

`core/knowledge/tests/` (the tables' rules, the collections, the kinds and adding documents, on SQLite; the clamd client against a fake clamd in the test's own process; `clamd.conf` against the settings; the result contract and the PDF schema against it, and reading text files, PDFs and Office files in real child processes, with a child that runs past its deadline and a stand-in for the second PDF reader; ingest through a real worker and a stand-in scanner; OCR against a stand-in model server; retry and removal around a real worker), `apps/server/tests/test_api.py` (the scanner in health), `apps/server/tests/test_knowledge.py` (the collection, upload, retry and removal routes and their guards), `apps/server/tests/test_worker.py` (the worker command reading an upload) and `apps/server/tests/test_migrate.py` (the same rules in the migrated database, and SQLite refusing a `DELETE`), all in `just test`; on PostgreSQL, `apps/server/tests/test_postgres.py` (a collection created, refused a second time, listed and viewed as the app role, forced row-level security, no `DELETE` on collections or documents, another organisation's rows out of reach, the duplicate index, a racing upload answered as a duplicate, an upload read by the worker).
