import uuid
from pathlib import Path

from app.core.config import settings

def pdf_path(org_id: uuid.UUID, document_id: uuid.UUID) -> Path:
    return settings.storage_dir / str(org_id) / f"{document_id}.pdf"

def save_pdf(org_id: uuid.UUID, document_id: uuid.UUID, data: bytes) -> Path:
    path = pdf_path(org_id, document_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path

def delete_pdf(org_id: uuid.UUID, document_id: uuid.UUID) -> None:
    pdf_path(org_id, document_id).unlink(missing_ok=True)
