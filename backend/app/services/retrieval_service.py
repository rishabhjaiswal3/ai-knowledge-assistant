"""Semantic search over one organization's chunks.

    question vector ──► pgvector cosine search ──► top k chunks (text + filename + page + similarity)

Every query is filtered by org_id (and only `ready` documents), so one tenant can never
retrieve another tenant's chunks. org_id must come from the caller's credentials, never the request body.
"""
import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page_number: int
    text: str
    similarity: float  # cosine similarity, higher = closer in meaning

    @property
    def reference(self) -> str:
        return f"{self.filename} — Page {self.page_number}"


def validate_question(question: str) -> str:
    """Normalise whitespace and enforce length limits. Returns the cleaned question."""
    question = " ".join(question.split())
    if not question:
        raise AppError("Question cannot be empty")
    if len(question) > settings.max_question_chars:
        raise AppError(f"Question is too long (max {settings.max_question_chars} characters)")
    return question


_SEMANTIC_SQL = text(
    """
    SELECT c.id, c.document_id, d.filename, c.page_number, c.text,
           1 - (c.embedding <=> CAST(:qvec AS vector)) AS similarity
    FROM chunks c
    JOIN documents d ON d.id = c.document_id AND d.org_id = :org_id AND d.status = 'ready'
    WHERE c.org_id = :org_id
    ORDER BY c.embedding <=> CAST(:qvec AS vector)
    LIMIT :k
    """
)


def semantic_search(db: Session, org_id: uuid.UUID, query_vector: list[float], k: int = 5) -> list[RetrievedChunk]:
    """The k chunks of this org closest in meaning to the question (pgvector cosine)."""
    if not isinstance(org_id, uuid.UUID):
        raise TypeError("org_id must be a UUID from the authenticated caller")
    rows = db.execute(_SEMANTIC_SQL, {"qvec": str(query_vector), "org_id": org_id, "k": k}).all()
    db.rollback()  # end the read transaction
    return [
        RetrievedChunk(r.id, r.document_id, r.filename, r.page_number, r.text, round(float(r.similarity), 4))
        for r in rows
    ]
