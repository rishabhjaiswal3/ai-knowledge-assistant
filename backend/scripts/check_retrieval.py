"""Feature 5 "Done when": retrieve() returns the right pages and never another org's chunks.

Run from backend/:  uv run python -m scripts.check_retrieval "your question" ["another question" ...]
For every organization it prints the top hits and fails if any hit belongs to a different org.
"""
import sys

from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.models import Organization
from app.services.retrieval_service import retrieve

questions = sys.argv[1:] or ["What is the maximum number of pages per PDF?"]
failures = 0

with SessionLocal() as db:
    orgs = db.scalars(select(Organization).order_by(Organization.created_at)).all()
    owner = dict(db.execute(text("SELECT id, org_id FROM documents")).all())  # document → org

    for org in orgs:
        for question in questions:
            hits = retrieve(db, org.id, question, k=3)
            print(f"\n[{org.name}] {question}")
            if not hits:
                print("   (no results)")
            for h in hits:
                leaked = owner.get(h.document_id) != org.id
                failures += leaked
                print(
                    f"   {'LEAK!' if leaked else 'ok  '} {h.reference:<55} "
                    f"sim={h.similarity} rrf={h.score} via={h.matched_by}"
                )

print(f"\n{'FAILED: ' + str(failures) + ' cross-org results' if failures else 'PASSED: no cross-org results'}")
sys.exit(1 if failures else 0)
