from pydantic import BaseModel, Field

from app.core.config import settings


class ClassifyRequest(BaseModel):
    question: str = Field(min_length=1, max_length=settings.max_question_chars)


class ClassifyResponse(BaseModel):
    question_type: str
    confidence: float
    low_confidence: bool
    route: str  # answer | decision_pipeline | out_of_scope
    probabilities: dict[str, float]
