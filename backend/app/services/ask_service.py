"""The visitor question pipeline — direct retrieval-augmented answering.

    token ─► org_id                     (only trusted source of the tenant)
    question ─► validate ─► rate limits
             ─► Titan embedding (vector)
             ─► semantic search: top 5 chunks of THIS org (pgvector cosine)
             ─► LLM answers using only those 5 chunks
             ─► citations verified in code ─► logged ─► response

Every question is answered on its own (no conversation memory).
"""
import logging
import time
import uuid
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import prompts
from app.core import llm
from app.core.config import settings
from app.core.embeddings import embed_query
from app.core.exceptions import AppError, RateLimitExceededError
from app.core.rate_limit import SlidingWindowLimiter
from app.models import Question, QuestionStatus
from app.services import assistant_service
from app.services.retrieval_service import RetrievedChunk, semantic_search, validate_question

logger = logging.getLogger(__name__)

TOP_K = 5  # the 5 most similar chunks go to the LLM
NOT_FOUND = "The knowledge base doesn't contain this information."
NO_DOCUMENTS = "This assistant has no processed documents yet."
UNAVAILABLE = "The assistant is temporarily unavailable. Please try again in a moment."

_visitor_limiter = SlidingWindowLimiter(settings.ask_rate_limit_per_minute, 60)


@dataclass
class AskResult:
    status: QuestionStatus
    answer: str
    references: list[dict] = field(default_factory=list)
    latency_ms: int = 0


def _references(chunks: list[RetrievedChunk], cited: list) -> list[dict]:
    """Only citations that point to chunks we actually gave the model (in cited order, unique)."""
    refs, seen_idx, seen_pages = [], set(), set()
    for n in cited:
        if isinstance(n, int) and 1 <= n <= len(chunks) and n not in seen_idx:
            seen_idx.add(n)
            c = chunks[n - 1]
            if c.reference in seen_pages:  # two chunks from the same page → one source
                continue
            seen_pages.add(c.reference)
            refs.append(
                {
                    "index": n,
                    "filename": c.filename,
                    "page_number": c.page_number,
                    "reference": c.reference,
                    "snippet": c.text[:240],
                }
            )
    return refs


def _check_daily_limit(db: Session, org_id: uuid.UUID) -> None:
    today = db.scalar(
        select(func.count())
        .select_from(Question)
        .where(Question.org_id == org_id, Question.created_at >= func.date_trunc("day", func.now()))
    )
    if today >= settings.ask_daily_limit_per_org:
        raise RateLimitExceededError("This assistant has reached its daily question limit. Please try tomorrow.")


def ask(db: Session, token: str, question: str, client_ip: str) -> AskResult:
    started = time.monotonic()
    org_id, _org_name = assistant_service.resolve_token(db, token)  # 401 if invalid
    question = validate_question(question)  # 400 if empty / too long
    _visitor_limiter.check(f"{token}:{client_ip}")  # 429
    _check_daily_limit(db, org_id)  # 429

    best_similarity: float | None = None
    tokens_in = tokens_out = 0
    error: str | None = None

    try:
        # 1. Embed the question.
        vector = embed_query(question)
        # 2. Semantic search: the 5 closest chunks of this organization only.
        chunks = semantic_search(db, org_id, vector, k=TOP_K)
        best_similarity = chunks[0].similarity if chunks else None

        if not chunks:
            result = AskResult(QuestionStatus.NO_ANSWER, NO_DOCUMENTS)
        else:
            # 3. The LLM answers using only these chunks.
            r = llm.call_tool(
                system=prompts.ANSWER_SYSTEM,
                user=f"{prompts.format_documents(chunks)}\n\n{prompts.wrap_question(question)}",
                tool_name=prompts.ANSWER_TOOL["name"],
                tool_description=prompts.ANSWER_TOOL["description"],
                schema=prompts.ANSWER_TOOL["schema"],
                max_tokens=1200,
            )
            tokens_in, tokens_out = r.input_tokens, r.output_tokens
            answer = str(r.data.get("answer", "")).strip()
            refs = _references(chunks, r.data.get("citations") or [])
            if r.data.get("answerable") and answer:
                result = AskResult(QuestionStatus.ANSWERED, answer, references=refs)
            else:
                result = AskResult(QuestionStatus.NO_ANSWER, answer or NOT_FOUND)
    except AppError as exc:  # e.g. Bedrock unavailable → clear message, logged as error
        error = exc.message
        result = AskResult(QuestionStatus.ERROR, UNAVAILABLE)
    except Exception as exc:
        logger.exception("Ask pipeline failed for org %s", org_id)
        error = type(exc).__name__
        result = AskResult(QuestionStatus.ERROR, UNAVAILABLE)

    result.latency_ms = round((time.monotonic() - started) * 1000)
    db.add(
        Question(
            org_id=org_id,
            question=question,
            status=result.status,
            answer=result.answer,
            references=result.references,
            best_similarity=best_similarity,
            latency_ms=result.latency_ms,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            error=error,
        )
    )
    db.commit()
    logger.info(
        "Ask org=%s status=%s sim=%s latency=%dms tokens=%d/%d",
        org_id, result.status, best_similarity, result.latency_ms, tokens_in, tokens_out,
    )
    return result
