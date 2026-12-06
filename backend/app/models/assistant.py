import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Assistant(Base):
    """A public assistant link for one organization: /a/<token>.

    The token is random and carries no information (no org id, email or secret). It is a
    shareable *capability* — it only allows asking questions of this org's knowledge base,
    and is rejected by every admin route. Regenerating revokes the old token.
    """

    __tablename__ = "assistants"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    token: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        # At most one active (not revoked) assistant per organization.
        Index(
            "uq_assistants_one_active_per_org",
            "org_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )
