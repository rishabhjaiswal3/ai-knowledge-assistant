"""Assistant links: one active random token per organization."""
import logging
import secrets
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.models import Assistant, Organization

logger = logging.getLogger(__name__)

TOKEN_BYTES = 32  # 256 bits of randomness → ~43 URL-safe characters
INVALID_LINK = "This assistant link is invalid or has been replaced."


def _new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def assistant_url(token: str) -> str:
    return f"{settings.public_app_url.rstrip('/')}/a/{token}"


def create_assistant(db: Session, org_id: uuid.UUID) -> Assistant:
    """Add an active assistant for the org (caller commits)."""
    assistant = Assistant(org_id=org_id, token=_new_token())
    db.add(assistant)
    return assistant


def get_active_assistant(db: Session, org_id: uuid.UUID) -> Assistant:
    """The org's current assistant; created on first use for orgs registered before Feature 6."""
    assistant = db.scalar(
        select(Assistant).where(Assistant.org_id == org_id, Assistant.revoked_at.is_(None))
    )
    if assistant is None:
        assistant = create_assistant(db, org_id)
        db.commit()
    return assistant


def regenerate(db: Session, org_id: uuid.UUID) -> Assistant:
    """Revoke the current token and issue a new one, atomically. The old URL stops working."""
    db.execute(
        update(Assistant)
        .where(Assistant.org_id == org_id, Assistant.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    assistant = create_assistant(db, org_id)
    db.commit()
    logger.info("Regenerated assistant token for org %s", org_id)
    return assistant


def resolve_token(db: Session, token: str) -> tuple[uuid.UUID, str]:
    """Visitor token → (org_id, org name). Raises AuthenticationError for unknown/revoked tokens.

    This is the ONLY way a public request gets an org_id.
    """
    if not token or len(token) > 64:
        raise AuthenticationError(INVALID_LINK)
    row = db.execute(
        select(Assistant.org_id, Organization.name)
        .join(Organization, Organization.id == Assistant.org_id)
        .where(Assistant.token == token, Assistant.revoked_at.is_(None))
    ).first()
    if row is None:
        raise AuthenticationError(INVALID_LINK)
    return row.org_id, row.name
