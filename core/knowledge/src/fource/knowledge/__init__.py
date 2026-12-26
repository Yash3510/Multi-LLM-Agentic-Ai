"""Collections of documents, and what reading them leaves behind."""

from fource.knowledge.collections import (
    collection_description,
    collection_name,
    create_collection,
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
    "Document",
    "DocumentPage",
    "DocumentState",
    "NotCollectionOwner",
    "PageSource",
    "ReasonCode",
    "ScanResult",
    "collection_description",
    "collection_name",
    "create_collection",
]
