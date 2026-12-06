"""Public auth endpoints. Thin: validate input, call the service, shape the response."""

from fastapi import APIRouter, status

from app.api.dependencies import DbSession
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: DbSession) -> TokenResponse:
    token = auth_service.register_organization(db, body.org_name, body.email, body.password)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    token = auth_service.authenticate(db, body.email, body.password)
    return TokenResponse(access_token=token)