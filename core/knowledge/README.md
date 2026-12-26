# fource-knowledge

Collections of documents and what reading them leaves behind (master plan §7.5, §7.7): collections, their documents and the documents' pages. Uploading, the malware scan, parsing and OCR are built into this package one step at a time.

**Owner:** R1 · **Page:** [knowledge](../../docs/architecture/knowledge.md)

## Public API

| Name | What it is |
| --- | --- |
| `Collection`, `Document`, `DocumentPage` | The `collections`, `documents` and `document_pages` tables, each row one organisation's. Collections and documents are never deleted |
| `Classification`, `DocumentState`, `ReasonCode`, `ScanResult`, `PageSource` | The values the tables hold ([knowledge](../../docs/architecture/knowledge.md#public-interface)) |

## Tests

```
uv run pytest core/knowledge
```
