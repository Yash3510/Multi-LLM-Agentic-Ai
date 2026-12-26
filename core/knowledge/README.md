# fource-knowledge

Collections of documents and what reading them leaves behind (master plan §7.5, §7.7): collections, their documents and the documents' pages. Collections can be made, listed and viewed; uploading, the malware scan, parsing and OCR are built into this package one step at a time.

**Owner:** R1 · **Page:** [knowledge](../../docs/architecture/knowledge.md)

## Public API

| Name | What it is |
| --- | --- |
| `Collection`, `Document`, `DocumentPage` | The `collections`, `documents` and `document_pages` tables, each row one organisation's. Collections and documents are never deleted |
| `create_collection(session, name=, description=, classification=, owner=)` | A new collection and its ledger entry; `CollectionNameTaken` |
| `get_collection(session, id)`, `collection_summary(session, id)`, `list_collections(session)` | The organisation's collections; `CollectionNotFound`. A `CollectionSummary` adds the owner's name and the document counts |
| `may_manage(collection, user_id, roles)` | True for the collection's owner and for an Admin |
| `collection_name`, `collection_description` | The rules for both, raising `ValueError` |
| `CollectionNotFound`, `CollectionNameTaken`, `NotCollectionOwner` | The errors, each with its code and status |
| `Classification`, `DocumentState`, `ReasonCode`, `ScanResult`, `PageSource` | The values the tables hold ([knowledge](../../docs/architecture/knowledge.md#public-interface)) |

## Tests

```
uv run pytest core/knowledge
```
