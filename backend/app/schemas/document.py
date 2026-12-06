"""Response shapes for the knowledge base endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # build from a SQLAlchemy Document

    id: uuid.UUID
    filename: str
    size_bytes: int
    page_count: int
    status: str
    error: str | None
    created_at: datetime


class DocumentLimits(BaseModel):
    document_count: int
    max_documents: int
    max_pages: int
    max_file_size_mb: int