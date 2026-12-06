"""Public auth endpoints. Thin: validate input, call the service, set or clear the cookie."""

from fastapi import APIRouter, Response, status

from app.api.cookies import clear_auth_cookie, set_auth_cookie
from app.api.dependencies import DbSession
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_204_NO_CONTENT)
def register(body: RegisterRequest, db: DbSession, response: Response) -> None:
    token = auth_service.register_organization(db, body.org_name, body.email, body.password)
    set_auth_cookie(response, token)


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
def login(body: LoginRequest, db: DbSession, response: Response) -> None:
    token = auth_service.authenticate(db, body.email, body.password)
    set_auth_cookie(response, token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    clear_auth_cookie(response)
