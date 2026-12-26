"""The values the knowledge tables hold."""

from enum import StrEnum


class Classification(StrEnum):
    """How widely something may be seen (master plan §7.5), lowest first."""

    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class DocumentState(StrEnum):
    SCANNING = "scanning"
    PARSING = "parsing"
    PARSED = "parsed"
    FAILED = "failed"


class ReasonCode(StrEnum):
    """Why a document failed. Ledger refs carry the code; only the row has the words."""

    UNREADABLE = "unreadable"
    TIMEOUT = "timeout"
    PAGE_LIMIT = "page_limit"
    NO_TEXT = "no_text"
    REFUSED = "refused"
    SCAN_LIMIT = "scan_limit"
    NO_OCR_MODEL = "no_ocr_model"
    OCR_REFUSED = "ocr_refused"
    OCR_FAILED = "ocr_failed"
    OCR_TOO_LARGE = "ocr_too_large"
    OCR_CUT = "ocr_cut"
    OCR_LIMIT = "ocr_limit"
    RETRIES_EXHAUSTED = "retries_exhausted"


class ScanResult(StrEnum):
    CLEAN = "clean"
    FLAGGED = "flagged"
    NOT_SCANNED = "not_scanned"  # no scanner: never shown as passed (master plan §6.1)


class PageSource(StrEnum):
    TEXT = "text"
    PENDING = "pending"  # no readable text; waiting for OCR
    OCR = "ocr"
