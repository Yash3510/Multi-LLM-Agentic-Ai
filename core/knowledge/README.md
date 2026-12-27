# fource-knowledge

Collections of documents and what reading them leaves behind (master plan §7.5, §7.7): collections, their documents and the documents' pages. Collections can be made, listed and viewed, text files, PDFs and Office files uploaded to them, and the worker scans and reads those; OCR, retry and removal are built into this package one step at a time.

**Owner:** R1 · **Page:** [knowledge](../../docs/architecture/knowledge.md)

## Public API

| Name | What it is |
| --- | --- |
| `Collection`, `Document`, `DocumentPage` | The `collections`, `documents` and `document_pages` tables, each row one organisation's. Collections and documents are never deleted |
| `create_collection(session, name=, description=, classification=, owner=)` | A new collection and its ledger entry; `CollectionNameTaken` |
| `get_collection(session, id)`, `collection_summary(session, id)`, `list_collections(session)` | The organisation's collections; `CollectionNotFound`. A `CollectionSummary` adds the owner's name and the document counts |
| `add_document(session, storage, collection, chunks, name=, kind=, max_bytes=, actor=)` | Stores the file, records the document and queues its ingest; content already there answers `Added(document, duplicate=True)`. `InvalidFileName`, `FileTooLarge` |
| `list_documents(session, collection_id)`, `document_summary(session, id)` | Documents with their file's name and size, who added them and each one's state as shown (`failed`, `retries_exhausted`, when its job has failed for good), newest first, without removed ones |
| `knowledge_jobs(database, storage, scanner, reader, limits)`, `ingest_handler(…)` | The worker's handlers: [ingest](../../docs/architecture/knowledge.md#ingest) scans and reads an uploaded file and records its pages, or why it failed |
| `kind_of(name)`, `first_bytes_match(kind, head, complete=)`, `KINDS`, `SNIFF_BYTES` | Which files are taken: `.txt`, `.md`, `.csv`, as UTF-8 text with no NUL, `.pdf`, starting `%PDF-`, and `.docx`, `.xlsx`, `.pptx`, starting with a zip's header |
| `file_name`, `file_too_large`, `FILE_NAME_LENGTH`, `INGEST` | A document's name and size refusals, and the ingest job's kind |
| `open_scanner(settings)`, `Scanner`, `ClamdScanner`, `NoScanner`, `Scan` | The [malware scanner](../../docs/architecture/knowledge.md#malware-scanning): `scan(path)` and `ping()` |
| `ScanLimit`, `ScannerUnavailable` | A file that can't be scanned whole; no verdict |
| `Reader(limits, pdf)`, `Limits.from_settings`, `Read`, `Failed` | [Reads](../../docs/architecture/knowledge.md#reading-a-document) one file in a child process: its pages, or why not |
| `ReaderResult`, `Page`, `Block` | What reading gives |
| `PdfBackend`, `PDFIUM`, `pdf_backends(settings)` | The [PDF readers](../../docs/architecture/knowledge.md#pdfs), in the order they are tried. Their contract is `pdf-pages.schema.json` |
| `run_child(argv, request, out=, seconds=)`, `ChildOutcome`, `Finished`, `ChildUnreadable`, `Crashed`, `TimedOut` | One reading child under a deadline |
| `may_manage(collection, user_id, roles)` | True for the collection's owner and for an Admin |
| `collection_name`, `collection_description` | The rules for both, raising `ValueError` |
| `CollectionNotFound`, `CollectionNameTaken`, `NotCollectionOwner`, `InvalidFileName`, `UnsupportedFileType` | The errors, each with its code and status |
| `Classification`, `DocumentState`, `ReasonCode`, `ScanResult`, `PageSource` | The values the tables hold ([knowledge](../../docs/architecture/knowledge.md#public-interface)) |

## Notices

`stubs/pypdfium2.pyi` types the little of pypdfium2 that is called; `NOTICE` holds the credits asked for by the licences inside pypdfium2 ([ADR-0024](../../docs/adr/0024-pdf-readers.md)), lxml and Pillow ([ADR-0050](../../docs/adr/0050-licences-inside-lxml-and-pillow.md)).

## Tests

```
uv run pytest core/knowledge
```
