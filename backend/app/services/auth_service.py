"""Account business logic: registration, login and resolving the current user.

Plain Python: takes a Session, raises domain errors, knows nothing about HTTP.
"""

import uuid

import jwt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models import Organization, User
from app.services import assistant_service

EMAIL_TAKEN = "Email already registered"
INVALID_CREDENTIALS = "Invalid email or password"


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def register_organization(db: Session, org_name: str, email: str, password: str) -> str:
    """Create an organization with its first user. Returns an access token."""
    email = _normalize_email(email)
    if _find_user_by_email(db, email):
        raise ConflictError(EMAIL_TAKEN)

    org = Organization(name=org_name)
    db.add(org)
    db.flush()  # assigns org.id before the user references it

    user = User(org_id=org.id, email=email, password_hash=hash_password(password))
    db.add(user)
    assistant_service.create_assistant(db, org.id)  # every org gets an assistant link
    try:
        db.commit()
    except IntegrityError as exc:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise ConflictError(EMAIL_TAKEN) from exc

    return create_access_token(user.id, org.id)


def authenticate(db: Session, email: str, password: str) -> str:
    """Check credentials. Returns an access token.

    Uses one message for "unknown email" and "wrong password" so nobody can probe
    which emails are registered.
    """
    user = _find_user_by_email(db, _normalize_email(email))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthenticationError(INVALID_CREDENTIALS)
    return create_access_token(user.id, user.org_id)


def get_user_from_token(db: Session, token: str) -> User:
    """Resolve an admin JWT to its user. Raises AuthenticationError if invalid."""
    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired token") from exc

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("User no longer exists")
    return user


def get_organization_name(db: Session, org_id: uuid.UUID) -> str:
    org = db.get(Organization, org_id)
    return org.name if org else ""