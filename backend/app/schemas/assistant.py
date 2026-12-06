from datetime import datetime

from pydantic import BaseModel


class AssistantOut(BaseModel):
    url: str
    token: str
    created_at: datetime


class PublicAssistantOut(BaseModel):
    org_name: str  # the only thing a visitor learns about the organization
