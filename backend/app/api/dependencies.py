"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError
from app.db.session import get_db
from app.models import User
from app.services import auth_service

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """The logged-in admin user. user.org_id is the ONLY trusted source of the tenant id."""
    if creds is None:
        raise AuthenticationError("Not authenticated")
    return auth_service.get_user_from_token(db, creds.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]