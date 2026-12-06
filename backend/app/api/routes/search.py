"""Admin-only retrieval test: lets an org check what its knowledge base returns for a question."""
from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.search import SearchHit, SearchRequest
from app.services import retrieval_service

router = APIRouter(prefix="/api/admin/search", tags=["search"])


@router.post("", response_model=list[SearchHit])
def search(body: SearchRequest, user: CurrentUser, db: DbSession) -> list[SearchHit]:
    # org_id comes only from the login cookie — never from the request body.
    hits = retrieval_service.retrieve(db, user.org_id, body.question, body.k)
    return [SearchHit(**asdict(h), reference=h.reference) for h in hits]
