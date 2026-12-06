import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QuestionStatus(StrEnum):
    ANSWERED = "answered"
    NO_ANSWER = "no_answer"  # knowledge base doesn't contain it / out of scope
    HUMAN_REVIEW = "human_review"  # decision couldn't be made safely
    ERROR = "error"  # LLM / service failure


class Question(Base):
    """Every visitor question is logged (powers the Usage page and debugging)."""

    __tablename__ = "questions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(Text)
    question_type: Mapped[str | None] = mapped_column(String(30))
    type_confidence: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20))
    answer: Mapped[str | None] = mapped_column(Text)
    references: Mapped[list | None] = mapped_column(JSON)
    decisions: Mapped[dict | None] = mapped_column(JSON)
    best_similarity: Mapped[float | None] = mapped_column(Float)
    latency_ms: Mapped[int] = mapped_column(Integer)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_questions_org_created", "org_id", "created_at"),)
