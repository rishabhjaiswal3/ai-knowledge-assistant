"""Import every model here so Alembic and SQLAlchemy see all tables."""

from app.models.organization import Organization
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.chunk import Chunk
from app.models.assistant import Assistant
from app.models.question import Question, QuestionStatus

__all__ = ["Organization", "User", "Document", "DocumentStatus", "Chunk", "Assistant", "Question", "QuestionStatus"]
