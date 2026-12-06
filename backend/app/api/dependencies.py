"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.api.cookies import ACCESS_COOKIE
from app.core.exceptions import AuthenticationError
from app.db.session import get_db
from app.models import User
from app.services import auth_service

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    token: Annotated[str | None, Cookie(alias=ACCESS_COOKIE)] = None,
) -> User:
    """The logged-in admin user, from the HTTP-only cookie.

    user.org_id is the ONLY trusted source of the tenant id.
    """
    if not token:
        raise AuthenticationError("Not authenticated")
    return auth_service.get_user_from_token(db, token)


CurrentUser = Annotated[User, Depends(get_current_user)]
