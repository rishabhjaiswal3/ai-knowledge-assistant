import logging
import uuid
from pathlib import PurePath

import pymupdf
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import settings
from app.core.exceptions import ConflictError, FileTooLargeError, InvalidFileError, NotFoundError
from app.models import Document
from app.schemas.document import DocumentLimits

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"
MAX_FILENAME_LENGTH = 255


def count_documents(db: Session, org_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Document).where(Document.org_id == org_id))


def get_limits(db: Session, org_id: uuid.UUID) -> DocumentLimits:
    return DocumentLimits(
        document_count=count_documents(db, org_id),
        max_documents=settings.max_documents_per_org,
        max_pages=settings.max_pages_per_pdf,
        max_file_size_mb=settings.max_file_size_mb,
    )


def _clean_filename(filename: str | None) -> str:
    """Keep only the base name (no folders) for display."""
    name = PurePath(filename or "").name.strip()
    return (name or "document.pdf")[:MAX_FILENAME_LENGTH]


def _count_pdf_pages(data: bytes) -> int:
    """Open the bytes as a real PDF. Raises InvalidFileError if it isn't one."""
    if not data.startswith(PDF_MAGIC):
        raise InvalidFileError("Invalid PDF")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise InvalidFileError("Invalid PDF: password-protected PDFs are not supported")
            pages = pdf.page_count
    except InvalidFileError:
        raise
    except Exception as exc:  # pymupdf raises various errors for corrupt files
        raise InvalidFileError("Invalid PDF") from exc
    if pages < 1:
        raise InvalidFileError("Invalid PDF")
    return pages


def upload_document(db: Session, org_id: uuid.UUID, filename: str | None, data: bytes) -> Document:
    """Validate and store one PDF. Checks run cheapest-first."""
    if count_documents(db, org_id) >= settings.max_documents_per_org:
        raise ConflictError(f"Document limit ({settings.max_documents_per_org}) reached")

    if len(data) > settings.max_file_size_bytes:
        raise FileTooLargeError(f"File exceeds {settings.max_file_size_mb} MB")

    page_count = _count_pdf_pages(data)
    if page_count > settings.max_pages_per_pdf:
        raise InvalidFileError(
            f"PDF has {page_count} pages; max is {settings.max_pages_per_pdf}"
        )

    document = Document(
        org_id=org_id,
        filename=_clean_filename(filename),
        size_bytes=len(data),
        page_count=page_count,
    )
    db.add(document)
    db.flush()  # assigns document.id, used as the stored file name

    try:
        storage.save_pdf(org_id, document.id, data)
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_pdf(org_id, document.id)  # don't leave an orphan file behind
        raise

    logger.info("Uploaded document %s (%d pages) for org %s", document.id, page_count, org_id)
    return document

def list_documents(db: Session, org_id: uuid.UUID) -> list[Document]:
    """All documents of this org, newest first."""
    return list(
        db.scalars(
            select(Document).where(Document.org_id == org_id).order_by(Document.created_at.desc())
        )
    )


def delete_document(db: Session, org_id: uuid.UUID, document_id: uuid.UUID) -> None:
    """Delete one document of this org: DB row first, then the stored file."""
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.org_id == org_id)
    )
    if document is None:
        raise NotFoundError("Document not found")  # same answer for other orgs' documents

    db.delete(document)
    db.commit()
    try:
        storage.delete_pdf(org_id, document_id)
    except Exception:
        # The row is gone; a leftover file is harmless and invisible. Log and move on.
        logger.exception("Could not delete stored file for document %s", document_id)
    logger.info("Deleted document %s for org %s", document_id, org_id)
