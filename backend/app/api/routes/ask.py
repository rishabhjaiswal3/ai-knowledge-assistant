"""Public question endpoint used by the visitor chat and the embedded assistant (no login)."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.api.dependencies import DbSession
from app.models import QuestionStatus
from app.schemas.ask import AskRequest, AskResponse
from app.services import ask_service

router = APIRouter(prefix="/api/public", tags=["public"])


@router.post("/ask", response_model=AskResponse, responses={503: {"description": "Assistant unavailable"}})
def ask(body: AskRequest, request: Request, db: DbSession):
    # org_id is derived from the assistant token inside the service — never from the request.
    client_ip = request.client.host if request.client else "unknown"
    history = [t.model_dump() for t in body.history]
    result = ask_service.ask(db, body.token, body.question, client_ip, history)
    if result.status == QuestionStatus.ERROR:  # logged; tell the visitor clearly
        return JSONResponse(status_code=503, content={"detail": result.answer})
    return AskResponse(
        status=result.status,
        answer=result.answer,
        question_type=result.question_type,
        type_confidence=result.type_confidence,
        references=result.references,
        decision=result.decision,
        latency_ms=result.latency_ms,
    )
