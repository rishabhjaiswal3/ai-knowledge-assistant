"""Isolation check: semantic search never returns another organization's chunks.

Run from backend/:  uv run python -m scripts.check_retrieval "your question" ["another question" ...]
For every organization it prints the top 5 hits and fails if any hit belongs to a different org.
"""
import sys

from sqlalchemy import select, text

from app.core.embeddings import embed_query
from app.db.session import SessionLocal
from app.models import Organization
from app.services.retrieval_service import semantic_search

questions = sys.argv[1:] or ["What is the deadline for the Merit Scholarship?"]
failures = 0

with SessionLocal() as db:
    orgs = db.scalars(select(Organization).order_by(Organization.created_at)).all()
    owner = dict(db.execute(text("SELECT id, org_id FROM documents")).all())  # document → org

    for question in questions:
        vector = embed_query(question)
        for org in orgs:
            hits = semantic_search(db, org.id, vector, k=5)
            print(f"\n[{org.name}] {question}")
            if not hits:
                print("   (no documents)")
            for h in hits:
                leaked = owner.get(h.document_id) != org.id
                failures += leaked
                print(f"   {'LEAK!' if leaked else 'ok  '} {h.reference:<55} similarity={h.similarity}")

print(f"\n{'FAILED: ' + str(failures) + ' cross-org results' if failures else 'PASSED: no cross-org results'}")
sys.exit(1 if failures else 0)
