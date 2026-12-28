"""What a job records of a document, the same whether ingest or OCR read its last page."""

import hashlib
import uuid
from pathlib import Path

import anyio
from sqlalchemy.ext.asyncio import AsyncSession

from fource.common import now
from fource.knowledge.models import Document
from fource.knowledge.values import DocumentState, ReasonCode
from fource.ledger import EntryType, append
from fource.storage import Storage

SPARE_SECONDS = 120  # in a job's lease: to copy the file out and record what came of it


async def copy_file(
    storage: Storage, session: AsyncSession, file_id: uuid.UUID, path: Path
) -> None:
    """The stored file written out. The store checks its hash as the last bytes arrive."""
    async with storage.open(session, file_id) as chunks, await anyio.open_file(path, "wb") as file:
        async for chunk in chunks:
            await file.write(chunk)


def failed(code: ReasonCode, reason: str) -> dict[str, object]:
    return {"state": DocumentState.FAILED, "reason_code": code, "reason": reason}


def all_read(text: str) -> dict[str, object]:
    """The columns of a document whose pages are all read, from their text a blank line apart:
    `parsed` with the text's hash, or `no_text`."""
    if not text.strip():
        return failed(ReasonCode.NO_TEXT, "No text could be read from this file.")
    return {
        "state": DocumentState.PARSED,
        "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "parsed_at": now(),
    }


async def append_parse_entry(
    session: AsyncSession, document: Document, *, actor: str, ocr_prompt: int | None = None
) -> None:
    """The `knowledge.document.parse` entry, from the document's row as it now stands."""
    refs = {
        "document": str(document.id),
        "outcome": document.state,
        "reason_code": document.reason_code,
        "reader": document.reader,
        "reader_version": document.reader_version,
        "pages": document.page_count,
        "ocr_pages": document.ocr_pages,
        "ocr_model": document.ocr_model,
        "ocr_prompt": ocr_prompt,
        "scan": document.scan,
        "scanner_version": document.scanner_version,
    }
    await append(
        session,
        EntryType.KNOWLEDGE_DOCUMENT_PARSE,
        actor=actor,
        inputs_sha256=document.sha256,
        outputs_sha256=document.text_sha256,
        refs={name: str(value) for name, value in refs.items() if value is not None},
    )
