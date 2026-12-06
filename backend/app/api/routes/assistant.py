"""Assistant link: admin management + the public lookup visitors hit first."""
from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.assistant import AssistantOut, PublicAssistantOut
from app.services import assistant_service

admin_router = APIRouter(prefix="/api/admin/assistant", tags=["assistant"])
public_router = APIRouter(prefix="/api/public/assistant", tags=["public"])


def _out(a) -> AssistantOut:
    return AssistantOut(url=assistant_service.assistant_url(a.token), token=a.token, created_at=a.created_at)


@admin_router.get("", response_model=AssistantOut)
def get_assistant(user: CurrentUser, db: DbSession) -> AssistantOut:
    return _out(assistant_service.get_active_assistant(db, user.org_id))


@admin_router.post("/regenerate", response_model=AssistantOut)
def regenerate_assistant(user: CurrentUser, db: DbSession) -> AssistantOut:
    return _out(assistant_service.regenerate(db, user.org_id))


@public_router.get("/{token}", response_model=PublicAssistantOut)
def get_public_assistant(token: str, db: DbSession) -> PublicAssistantOut:
    _, org_name = assistant_service.resolve_token(db, token)
    return PublicAssistantOut(org_name=org_name)
