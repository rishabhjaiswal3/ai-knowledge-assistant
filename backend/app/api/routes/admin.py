"""Admin endpoints. Every route here requires a logged-in user (CurrentUser)."""

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.auth import MeResponse
from app.services import auth_service

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser, db: DbSession) -> MeResponse:
    org_name = auth_service.get_organization_name(db, user.org_id)
    return MeResponse(email=user.email, org_name=org_name)