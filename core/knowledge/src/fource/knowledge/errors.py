from fource.common import FourceError


class CollectionNotFound(FourceError):
    """No such collection in this organisation."""

    code = "collection_not_found"
    status = 404


class CollectionNameTaken(FourceError):
    code = "collection_name_taken"
    status = 409


class NotCollectionOwner(FourceError):
    """Changing a collection takes its owner or an Admin."""

    code = "not_collection_owner"
    status = 403


class DocumentNotFound(FourceError):
    """No such document, or it was removed."""

    code = "document_not_found"
    status = 404


class DocumentNotFailed(FourceError):
    code = "document_not_failed"
    status = 409


class DocumentRefused(FourceError):
    """The malware scan refused it and its file is deleted, so there is nothing to read."""

    code = "document_refused"
    status = 409


class DuplicateDocument(FourceError):
    """The collection holds the same content in another document."""

    code = "duplicate_document"
    status = 409


class InvalidFileName(FourceError):
    code = "invalid_file_name"
    status = 422


class UnsupportedFileType(FourceError):
    """The name's extension is none a collection takes, or the bytes aren't what it says."""

    code = "unsupported_file_type"
    status = 415


class ScanLimit(FourceError):
    """The scanner couldn't scan the file whole. A partly scanned file never passes."""

    code = "scan_limit"
    status = 422


class ScannerUnavailable(FourceError):
    """No verdict: the scanner can't be reached, took too long or failed. Worth another try."""

    code = "scanner_unavailable"
    status = 503
