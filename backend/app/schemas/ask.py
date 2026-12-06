from pydantic import BaseModel, Field

from app.core.config import settings


class AskRequest(BaseModel):
    token: str = Field(min_length=1, max_length=64)
    question: str = Field(max_length=settings.max_question_chars)


class Reference(BaseModel):
    index: int
    filename: str
    page_number: int
    reference: str  # "File.pdf — Page 4"
    snippet: str


class AskResponse(BaseModel):
    status: str  # answered | no_answer
    answer: str
    references: list[Reference]
    latency_ms: int
