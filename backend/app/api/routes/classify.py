"""Admin-only: see how the System 1 classifier labels a question (for testing/tuning)."""
from fastapi import APIRouter

from app.ai import classifier
from app.api.dependencies import CurrentUser
from app.schemas.classify import ClassifyRequest, ClassifyResponse
from app.services.retrieval_service import validate_question

router = APIRouter(prefix="/api/admin/classify", tags=["classify"])


@router.post("", response_model=ClassifyResponse)
def classify_question(body: ClassifyRequest, user: CurrentUser) -> ClassifyResponse:
    result = classifier.classify(validate_question(body.question))
    return ClassifyResponse(
        question_type=result.question_type,
        confidence=result.confidence,
        low_confidence=result.low_confidence,
        route=result.route,
        probabilities=result.probabilities,
    )
