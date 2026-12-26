"""Collections of documents, and what reading them leaves behind."""

from fource.knowledge.collections import (
    CollectionSummary,
    collection_description,
    collection_name,
    collection_summary,
    create_collection,
    get_collection,
    list_collections,
    may_manage,
)
from fource.knowledge.documents import (
    FILE_NAME_LENGTH,
    INGEST,
    Added,
    add_document,
    file_name,
    file_too_large,
)
from fource.knowledge.errors import (
    CollectionNameTaken,
    CollectionNotFound,
    InvalidFileName,
    NotCollectionOwner,
    UnsupportedFileType,
)
from fource.knowledge.kinds import (
    KINDS,
    SNIFF_BYTES,
    Kind,
    KindInfo,
    first_bytes_match,
    kind_of,
)
from fource.knowledge.models import Collection, Document, DocumentPage
from fource.knowledge.values import (
    Classification,
    DocumentState,
    PageSource,
    ReasonCode,
    ScanResult,
)

__all__ = [
    "FILE_NAME_LENGTH",
    "INGEST",
    "KINDS",
    "SNIFF_BYTES",
    "Added",
    "Classification",
    "Collection",
    "CollectionNameTaken",
    "CollectionNotFound",
    "CollectionSummary",
    "Document",
    "DocumentPage",
    "DocumentState",
    "InvalidFileName",
    "Kind",
    "KindInfo",
    "NotCollectionOwner",
    "PageSource",
    "ReasonCode",
    "ScanResult",
    "UnsupportedFileType",
    "add_document",
    "collection_description",
    "collection_name",
    "collection_summary",
    "create_collection",
    "file_name",
    "file_too_large",
    "first_bytes_match",
    "get_collection",
    "kind_of",
    "list_collections",
    "may_manage",
]
