"""The visitor question pipeline (Features 7–9).

    token ─► org_id                                     (only trusted source of the tenant)
    question ─► validate ─► rate limits
             ─► Titan embedding (once)
             ─► System 1 classifier (reuses the embedding)
             ─► retrieve() — hybrid search, filtered by org_id
             ─► relevance gate (no LLM call if nothing relevant)
             ─► route:  answer            → Claude answers from the chunks only
                        decision_pipeline → decompose → parallel decisions → combine → Claude explains
             ─► verify citations ─► log ─► response
"""
import logging
import re
import time
import uuid
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import classifier, decisions, prompts
from app.ai.classifier import Classification
from app.ai.question_types import QuestionType
from app.core import llm
from app.core.config import settings
from app.core.embeddings import embed_query
from app.core.exceptions import AppError, RateLimitExceededError
from app.core.rate_limit import SlidingWindowLimiter
from app.models import Question, QuestionStatus
from app.services import assistant_service
from app.services.retrieval_service import (
    RetrievedChunk,
    document_names,
    overview_chunks,
    retrieve,
    validate_question,
)

logger = logging.getLogger(__name__)

NOT_FOUND = "The knowledge base doesn't contain this information."
OUT_OF_SCOPE = (
    "I can only answer questions about this organization's documents, and they don't cover this."
)
UNAVAILABLE = "The assistant is temporarily unavailable. Please try again in a moment."
RETRIEVE_K = 5  # at most 5 chunks go to the LLM per question
# Uncertain "decision" labels (e.g. hypothetical policy questions) get a normal grounded answer instead.
DECISION_MIN_CONFIDENCE = 0.5

_SMALL_TALK = re.compile(
    r"^\s*(hi+|hello|hey|hiya|yo|good\s+(morning|afternoon|evening)|thanks?|thank\s+you|thx|ok(ay)?|cool|great|"
    r"bye|goodbye|see\s+you)\b[\s!.,:)]*$",
    re.IGNORECASE,
)

_visitor_limiter = SlidingWindowLimiter(settings.ask_rate_limit_per_minute, 60)


class _Done(Exception):
    """Internal: a branch produced its result early."""


@dataclass
class AskResult:
    status: QuestionStatus
    answer: str
    question_type: str | None = None
    type_confidence: float | None = None
    references: list[dict] = field(default_factory=list)
    decision: dict | None = None
    latency_ms: int = 0


def _references(chunks: list[RetrievedChunk], cited: list[int]) -> list[dict]:
    """Keep only citations that point to chunks we actually gave the model (in cited order, unique)."""
    refs, seen = [], set()
    for n in cited:
        if isinstance(n, int) and 1 <= n <= len(chunks) and n not in seen:
            seen.add(n)
            c = chunks[n - 1]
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


def _is_relevant(chunks: list[RetrievedChunk]) -> bool:
    """Relevance gate. Vector similarity is the main signal; a strong keyword+vector match also passes."""
    if not chunks:
        return False
    best = max(c.similarity or 0.0 for c in chunks)
    if best >= settings.min_relevance_similarity:
        return True
    return any(c.matched_by == "both" and (c.similarity or 0) >= 0.07 for c in chunks[:2])


def _small_talk_reply(db: Session, org_id: uuid.UUID, org_name: str, question: str) -> str:
    if re.match(r"^\s*(thanks?|thank\s+you|thx)", question, re.IGNORECASE):
        return "You're welcome! Ask me anything else about our documents."
    if re.match(r"^\s*(bye|goodbye|see\s+you)", question, re.IGNORECASE):
        return "Goodbye! Come back any time."
    names = [n.rsplit(".", 1)[0].replace("_", " ") for n in document_names(db, org_id)]
    topics = f" I can help with: {', '.join(names)}." if names else ""
    return f"Hi! I'm {org_name}'s assistant.{topics} What would you like to know?"


def _answer(
    question: str, chunks: list[RetrievedChunk], system: str | None = None
) -> tuple[str, list[dict], bool, int, int]:
    r = llm.call_tool(
        system=system or prompts.ANSWER_SYSTEM,
        user=f"{prompts.format_documents(chunks)}\n\n{prompts.wrap_question(question)}",
        tool_name=prompts.ANSWER_TOOL["name"],
        tool_description=prompts.ANSWER_TOOL["description"],
        schema=prompts.ANSWER_TOOL["schema"],
    )
    answerable = bool(r.data.get("answerable")) and bool(str(r.data.get("answer", "")).strip())
    refs = _references(chunks, r.data.get("citations") or [])
    if answerable and not refs:
        answerable = False  # an answer without a verifiable source is not grounded
    return str(r.data.get("answer", "")).strip(), refs, answerable, r.input_tokens, r.output_tokens


_RESULT_TEXT = {"met": "met ✓", "not_met": "not met ✗", "unknown": "missing information"}


def _decision_answer(question: str, chunks: list[RetrievedChunk], report: decisions.DecisionReport):
    """LLM writes the summary + next step; the per-condition breakdown is built in code from the decisions,
    so the explanation always matches exactly what was decided."""
    index_of = {c.reference: i for i, c in enumerate(chunks, start=1)}
    rules = [d for d in report.decisions if d.type == "boolean"]

    facts = [f"Topic: {report.topic}", f"Rules combined with: {'AND' if report.logic == 'all' else 'OR'}",
             f"OUTCOME: {report.outcome}"]
    for d in rules:
        facts.append(f"- {d.name} | user: {d.input['user_value']} | {d.result} | source [{index_of.get(d.source, '?')}]")
    if report.missing_facts:
        facts.append(f"Missing information: {', '.join(report.missing_facts)}")

    r = llm.call_tool(
        system=prompts.DECISION_ANSWER_SYSTEM,
        user=(
            f"{prompts.format_documents(chunks)}\n\n{prompts.wrap_question(question)}\n\n"
            "<decision_result>\n" + "\n".join(facts) + "\n</decision_result>"
        ),
        tool_name=prompts.DECISION_EXPLAIN_TOOL["name"],
        tool_description=prompts.DECISION_EXPLAIN_TOOL["description"],
        schema=prompts.DECISION_EXPLAIN_TOOL["schema"],
        max_tokens=500,
    )
    lines = [str(r.data.get("summary", "")).strip(), "", "Here is how each condition applies:"]
    for d in rules:
        value = d.input["user_value"]
        you = "not stated" if value is None else {True: "yes", False: "no"}.get(value, str(value)) \
            if isinstance(value, bool) else str(value)
        cite = f" [{index_of[d.source]}]" if d.source in index_of else ""
        lines.append(f"- {d.name} — you: {you} → **{_RESULT_TEXT.get(str(d.result), d.result)}**{cite}")
    next_step = str(r.data.get("next_step", "")).strip()
    if next_step:
        lines += ["", next_step]
    answer = "\n".join(lines).strip()

    rule_sources = [index_of[d.source] for d in rules if d.source in index_of]
    rule_files = {chunks[n - 1].filename for n in rule_sources}
    extra = [
        n for n in (r.data.get("citations") or [])
        if isinstance(n, int) and 1 <= n <= len(chunks) and chunks[n - 1].filename in rule_files
    ][:2]
    return answer, _references(chunks, rule_sources + extra), r.input_tokens, r.output_tokens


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
    org_id, org_name = assistant_service.resolve_token(db, token)  # 401 if invalid
    question = validate_question(question)  # 400 if empty / too long
    _visitor_limiter.check(f"{token}:{client_ip}")  # 429
    _check_daily_limit(db, org_id)  # 429

    result = AskResult(status=QuestionStatus.ERROR, answer=UNAVAILABLE)
    classification: Classification | None = None
    best_similarity: float | None = None
    tokens_in = tokens_out = 0
    error: str | None = None

    try:
        if _SMALL_TALK.match(question):
            result = AskResult(QuestionStatus.ANSWERED, _small_talk_reply(db, org_id, org_name, question))
            result.question_type = "small_talk"
            raise _Done
        # Every question stands alone: no conversation memory.
        vector = embed_query(question)
        classification = classifier.classify(question, vector=vector)
        if classification.route == "summary":
            chunks = overview_chunks(db, org_id, per_doc=2, max_total=RETRIEVE_K)
            if not chunks:
                result = AskResult(QuestionStatus.NO_ANSWER, "There are no processed documents to summarise yet.")
            else:
                answer, refs, answerable, i, o = _answer(question, chunks, prompts.SUMMARY_SYSTEM)
                tokens_in, tokens_out = i, o
                result = AskResult(QuestionStatus.ANSWERED, answer, references=refs) if answerable \
                    else AskResult(QuestionStatus.NO_ANSWER, NOT_FOUND)
            raise _Done
        chunks = retrieve(db, org_id, question, k=RETRIEVE_K, query_vector=vector)
        best_similarity = max((c.similarity or 0.0 for c in chunks), default=0.0)
        relevant = _is_relevant(chunks)

        if classification.question_type == QuestionType.OUT_OF_SCOPE and best_similarity < 0.25:
            result = AskResult(QuestionStatus.NO_ANSWER, OUT_OF_SCOPE)
        elif not relevant:
            result = AskResult(QuestionStatus.NO_ANSWER, NOT_FOUND)
        elif classification.route == "decision_pipeline" and classification.confidence >= DECISION_MIN_CONFIDENCE:
            decomposition = decisions.decompose(question, chunks)
            tokens_in += decomposition.input_tokens
            tokens_out += decomposition.output_tokens
            d = decomposition.decomposition
            if d is not None and (not d.facts or not d.rules):
                # No personal facts (e.g. "what happens if my GPA drops?") → it's really a policy question.
                answer, refs, answerable, i, o = _answer(question, chunks)
                tokens_in, tokens_out = tokens_in + i, tokens_out + o
                result = AskResult(QuestionStatus.ANSWERED, answer, references=refs) if answerable \
                    else AskResult(QuestionStatus.NO_ANSWER, NOT_FOUND)
                raise _Done
            if d is None:
                report = decisions.DecisionReport("", "all", decisions.Outcome.HUMAN_REVIEW, failed=True)
            else:
                report = decisions.run_decisions(d, chunks, classification)
            if not report.decisions or (report.failed and not report.rule_results):
                # Nothing decidable: fall back to a normal grounded answer, flagged for review.
                answer, refs, answerable, i, o = _answer(question, chunks)
                tokens_in, tokens_out = tokens_in + i, tokens_out + o
                status = QuestionStatus.HUMAN_REVIEW if answerable else QuestionStatus.NO_ANSWER
                result = AskResult(status, answer if answerable else NOT_FOUND, references=refs if answerable else [],
                                   decision=report.to_json() if report.decisions else None)
            else:
                answer, refs, i, o = _decision_answer(question, chunks, report)
                tokens_in, tokens_out = tokens_in + i, tokens_out + o
                status = (
                    QuestionStatus.HUMAN_REVIEW
                    if report.outcome == decisions.Outcome.HUMAN_REVIEW
                    else QuestionStatus.ANSWERED
                )
                result = AskResult(status, answer, references=refs, decision=report.to_json())
        else:
            answer, refs, answerable, i, o = _answer(question, chunks)
            tokens_in, tokens_out = tokens_in + i, tokens_out + o
            result = (
                AskResult(QuestionStatus.ANSWERED, answer, references=refs)
                if answerable
                else AskResult(QuestionStatus.NO_ANSWER, NOT_FOUND)
            )
    except _Done:
        pass
    except AppError as exc:  # e.g. Bedrock unavailable → clear message, logged as error
        error = exc.message
        result = AskResult(QuestionStatus.ERROR, UNAVAILABLE)
    except Exception as exc:
        logger.exception("Ask pipeline failed for org %s", org_id)
        error = type(exc).__name__
        result = AskResult(QuestionStatus.ERROR, UNAVAILABLE)

    result.latency_ms = round((time.monotonic() - started) * 1000)
    if classification and result.question_type is None:
        result.question_type = str(classification.question_type)
        result.type_confidence = classification.confidence

    db.add(
        Question(
            org_id=org_id,
            question=question,
            question_type=result.question_type,
            type_confidence=result.type_confidence,
            status=result.status,
            answer=result.answer,
            references=result.references,
            decisions=result.decision,
            best_similarity=best_similarity,
            latency_ms=result.latency_ms,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            error=error,
        )
    )
    db.commit()
    logger.info(
        "Ask org=%s type=%s status=%s sim=%s latency=%dms tokens=%d/%d",
        org_id, result.question_type, result.status, best_similarity, result.latency_ms, tokens_in, tokens_out,
    )
    return result
