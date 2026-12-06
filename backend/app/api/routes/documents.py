"""Knowledge base endpoints (admin only). Thin: read the upload, call the service."""

import uuid

from fastapi import APIRouter, File, UploadFile, status

from app.api.dependencies import CurrentUser, DbSession
from app.core.config import settings
from app.schemas.document import DocumentLimits, DocumentOut
from app.services import document_service

router = APIRouter(prefix="/api/admin/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(user: CurrentUser, db: DbSession, file: UploadFile = File(...)) -> DocumentOut:
    # Read at most one byte over the limit: enough to know it's too big,
    # without loading a huge upload into memory.
    data = file.file.read(settings.max_file_size_bytes + 1)
    document = document_service.upload_document(db, user.org_id, file.filename, data)
    return DocumentOut.model_validate(document)


@router.get("", response_model=list[DocumentOut])
def list_documents(user: CurrentUser, db: DbSession) -> list[DocumentOut]:
    return [DocumentOut.model_validate(d) for d in document_service.list_documents(db, user.org_id)]


@router.get("/limits", response_model=DocumentLimits)
def get_limits(user: CurrentUser, db: DbSession) -> DocumentLimits:
    return document_service.get_limits(db, user.org_id)

@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    document_service.delete_document(db, user.org_id, document_id)
