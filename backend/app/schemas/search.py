"""Shapes for the admin "test your knowledge base" search."""
import uuid

from pydantic import BaseModel, Field

from app.core.config import settings


class SearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=settings.max_question_chars)
    k: int = Field(default=5, ge=1, le=settings.max_retrieve_k)


class SearchHit(BaseModel):
    document_id: uuid.UUID
    filename: str
    page_number: int
    reference: str
    text: str
    score: float
    similarity: float | None
    matched_by: str
