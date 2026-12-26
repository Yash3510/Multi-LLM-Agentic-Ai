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
from fource.knowledge.errors import CollectionNameTaken, CollectionNotFound, NotCollectionOwner
from fource.knowledge.models import Collection, Document, DocumentPage
from fource.knowledge.values import (
    Classification,
    DocumentState,
    PageSource,
    ReasonCode,
    ScanResult,
)

__all__ = [
    "Classification",
    "Collection",
    "CollectionNameTaken",
    "CollectionNotFound",
    "CollectionSummary",
    "Document",
    "DocumentPage",
    "DocumentState",
    "NotCollectionOwner",
    "PageSource",
    "ReasonCode",
    "ScanResult",
    "collection_description",
    "collection_name",
    "collection_summary",
    "create_collection",
    "get_collection",
    "list_collections",
    "may_manage",
]
