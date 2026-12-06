"""Knowledge base endpoints (admin only). Thin: read the upload, call the service."""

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


@router.get("/limits", response_model=DocumentLimits)
def get_limits(user: CurrentUser, db: DbSession) -> DocumentLimits:
    return document_service.get_limits(db, user.org_id)