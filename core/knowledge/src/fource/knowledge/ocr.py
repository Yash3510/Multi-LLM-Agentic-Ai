"""OCR (ADR-0049): pages with no text are read by a vision model, through the model gateway."""

from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from fource.jobs import enqueue
from fource.knowledge.models import Document
from fource.knowledge.records import failed
from fource.knowledge.values import ReasonCode
from fource.models import Gateway

OCR = "knowledge.ocr"
_NO_MODEL = (
    "This file has pages with no text, and no model is set up to read them "
    "(FOURCE_KNOWLEDGE_OCR_MODEL and the model server)."
)


@dataclass(frozen=True)
class OcrSetup:
    gateway: Gateway
    model: str  # the vision model's id on the model server


def barred(ocr: OcrSetup | None, pages: int, cap: int) -> dict[str, object] | None:
    """Why `pages` pages with no text can't go to a model, as a failed document's columns, or
    None when they can. It is asked before any call is made."""
    if ocr is None or not ocr.gateway.configured:
        return failed(ReasonCode.NO_OCR_MODEL, _NO_MODEL)
    if cap and pages > cap:
        reason = (
            f"{pages} pages of this file have no text, more than the {cap} a model may read "
            "(FOURCE_KNOWLEDGE_OCR_MAX_PAGES). An administrator can raise the cap or set it "
            "to 0, which removes it."
        )
        return failed(ReasonCode.OCR_LIMIT, reason)
    return None


async def queue_ocr(
    session: AsyncSession, document: Document, first: int, payload: Mapping[str, object]
) -> None:
    """The job that reads the next pages, from page `first`, committed with what was read
    before it. The document points at it, so no other job of the document's records."""
    key = f"{OCR}:{document.id}:{first}"
    document.job_id = await enqueue(session, OCR, payload, key=key)
