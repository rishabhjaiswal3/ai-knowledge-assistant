"""Hybrid retrieval over one organization's chunks.

    question ──► Titan embedding ──► vector search (cosine, pgvector HNSW) ─┐
             └─────────────────────► keyword search (Postgres full-text)  ──┴► Reciprocal Rank Fusion ─► top k

Every query is filtered by org_id (and only `ready` documents), so one tenant can never
retrieve another tenant's chunks. org_id must come from the caller's credentials, never the request body.
"""
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.embeddings import embed_query
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

RRF_K = 60  # standard Reciprocal Rank Fusion constant
CANDIDATES_PER_METHOD = 40  # how many hits each method contributes before fusion


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page_number: int
    text: str
    score: float  # fused RRF score — use for ranking
    similarity: float | None  # cosine similarity 0..1 (None if found only by keywords) — use for relevance gates
    matched_by: str  # "vector", "keyword" or "both"

    @property
    def reference(self) -> str:
        return f"{self.filename} — Page {self.page_number}"


_HYBRID_SQL = text(
    """
    WITH vector_hits AS (
        SELECT c.id,
               1 - (c.embedding <=> CAST(:qvec AS vector)) AS similarity,
               row_number() OVER (ORDER BY c.embedding <=> CAST(:qvec AS vector)) AS rnk
        FROM chunks c
        WHERE c.org_id = :org_id
        ORDER BY c.embedding <=> CAST(:qvec AS vector)
        LIMIT :candidates
    ),
    keyword_hits AS (
        SELECT c.id,
               row_number() OVER (ORDER BY ts_rank_cd(c.tsv, q) DESC) AS rnk
        FROM chunks c,
             -- OR the question's words (stop words removed) so natural questions still match
             CAST(NULLIF(replace(CAST(plainto_tsquery('english', :question) AS text), '&', '|'), '') AS tsquery) q
        WHERE c.org_id = :org_id AND c.tsv @@ q
        ORDER BY ts_rank_cd(c.tsv, q) DESC
        LIMIT :candidates
    ),
    fused AS (
        SELECT COALESCE(v.id, k.id) AS id,
               v.similarity,
               COALESCE(1.0 / (:rrf_k + v.rnk), 0) + COALESCE(1.0 / (:rrf_k + k.rnk), 0) AS score,
               CASE WHEN v.id IS NOT NULL AND k.id IS NOT NULL THEN 'both'
                    WHEN v.id IS NOT NULL THEN 'vector' ELSE 'keyword' END AS matched_by
        FROM vector_hits v
        FULL OUTER JOIN keyword_hits k ON k.id = v.id
    )
    SELECT c.id, c.document_id, d.filename, c.page_number, c.text,
           f.score, f.similarity, f.matched_by
    FROM fused f
    JOIN chunks c ON c.id = f.id AND c.org_id = :org_id
    JOIN documents d ON d.id = c.document_id AND d.org_id = :org_id AND d.status = 'ready'
    ORDER BY f.score DESC, f.similarity DESC NULLS LAST
    LIMIT :k
    """
)


def validate_question(question: str) -> str:
    """Normalise whitespace and enforce length limits. Returns the cleaned question."""
    question = " ".join(question.split())
    if not question:
        raise AppError("Question cannot be empty")
    if len(question) > settings.max_question_chars:
        raise AppError(f"Question is too long (max {settings.max_question_chars} characters)")
    return question


def retrieve(
    db: Session,
    org_id: uuid.UUID,
    question: str,
    k: int = 5,
    query_vector: list[float] | None = None,
) -> list[RetrievedChunk]:
    """Top-k chunks of this org for the question (hybrid vector + keyword search).

    Pass `query_vector` if the question was already embedded (e.g. by the classifier).
    """
    if not isinstance(org_id, uuid.UUID):
        raise TypeError("org_id must be a UUID from the authenticated caller")
    question = validate_question(question)
    k = max(1, min(k, settings.max_retrieve_k))
    if query_vector is None:
        query_vector = embed_query(question)

    # pgvector 0.8: keep scanning the HNSW index until enough rows pass the org_id filter.
    db.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    rows = db.execute(
        _HYBRID_SQL,
        {
            "qvec": str(query_vector),
            "question": question,
            "org_id": org_id,
            "candidates": max(CANDIDATES_PER_METHOD, k),
            "rrf_k": RRF_K,
            "k": k,
        },
    ).all()
    db.rollback()  # end the read transaction (also resets SET LOCAL)

    results = [
        RetrievedChunk(
            chunk_id=r.id,
            document_id=r.document_id,
            filename=r.filename,
            page_number=r.page_number,
            text=r.text,
            score=round(float(r.score), 6),
            similarity=round(float(r.similarity), 4) if r.similarity is not None else None,
            matched_by=r.matched_by,
        )
        for r in rows
    ]
    logger.info(
        "Retrieved %d chunks for org %s (best similarity %s)",
        len(results),
        org_id,
        max((c.similarity or 0 for c in results), default=None),
    )
    return results


_OVERVIEW_SQL = text(
    """
    SELECT c.id, c.document_id, d.filename, c.page_number, c.text
    FROM chunks c
    JOIN documents d ON d.id = c.document_id AND d.org_id = :org_id AND d.status = 'ready'
    WHERE c.org_id = :org_id AND c.chunk_index < :per_doc
    ORDER BY d.created_at, c.chunk_index
    LIMIT :max_total
    """
)


def overview_chunks(db: Session, org_id: uuid.UUID, per_doc: int = 2, max_total: int = 10) -> list[RetrievedChunk]:
    """The opening chunks of each of this org's documents — used to summarise the knowledge base."""
    rows = db.execute(_OVERVIEW_SQL, {"org_id": org_id, "per_doc": per_doc, "max_total": max_total}).all()
    db.rollback()
    return [
        RetrievedChunk(r.id, r.document_id, r.filename, r.page_number, r.text, 0.0, None, "overview")
        for r in rows
    ]


def document_names(db: Session, org_id: uuid.UUID) -> list[str]:
    rows = db.execute(
        text("SELECT filename FROM documents WHERE org_id = :org_id AND status = 'ready' ORDER BY created_at"),
        {"org_id": org_id},
    ).scalars().all()
    db.rollback()
    return list(rows)
