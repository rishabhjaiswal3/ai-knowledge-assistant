from pydantic import BaseModel, Field

from app.core.config import settings


class HistoryTurn(BaseModel):
    question: str = Field(max_length=settings.max_question_chars)
    answer: str = Field(max_length=2000)


class AskRequest(BaseModel):
    token: str = Field(min_length=1, max_length=64)
    question: str = Field(max_length=settings.max_question_chars)
    # Last few turns of this chat (kept in the browser; the server stores no session).
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)


class Reference(BaseModel):
    index: int
    filename: str
    page_number: int
    reference: str  # "File.pdf — Page 4"
    snippet: str


class AskResponse(BaseModel):
    status: str  # answered | no_answer | human_review
    answer: str
    question_type: str | None
    type_confidence: float | None
    references: list[Reference]
    decision: dict | None  # topic, logic, outcome, missing_facts, decisions[]
    latency_ms: int
