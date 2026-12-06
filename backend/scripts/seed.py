"""Seed two demo organizations with their PDFs (Feature 13).

Run from backend/:  uv run python -m scripts.seed
Idempotent: existing orgs/documents are reused. Uploads go through the normal upload service
(validation → storage); with STORAGE_BACKEND=s3 the ingest Lambda then processes them.
"""
import time
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Document, User
from app.services import assistant_service, auth_service, document_service

PDF_DIR = Path(__file__).resolve().parents[2] / "test-data" / "pdfs"
PASSWORD = "DemoPass123!"
ORGS = [
    ("Northbridge University", "admin@northbridge.example", "northbridge_university"),
    ("Acme Corporation", "hr@acmecorp.example", "acme_corporation"),
]


def main() -> None:
    with SessionLocal() as db:
        for name, email, folder in ORGS:
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                auth_service.register_organization(db, name, email, PASSWORD)
                user = db.scalar(select(User).where(User.email == email))
                print(f"Created {name}")
            existing = set(db.scalars(select(Document.filename).where(Document.org_id == user.org_id)))
            for pdf in sorted((PDF_DIR / folder).glob("*.pdf")):
                if pdf.name in existing:
                    continue
                document_service.upload_document(db, user.org_id, pdf.name, pdf.read_bytes())
                print(f"  uploaded {pdf.name}")

        print("\nWaiting for processing (ingest Lambda)…")
        org_ids = [db.scalar(select(User.org_id).where(User.email == e)) for _, e, _ in ORGS]
        for _ in range(60):
            db.expire_all()
            docs = db.scalars(select(Document).where(Document.org_id.in_(org_ids))).all()
            pending = [d for d in docs if d.status in ("uploaded", "processing")]
            if not pending:
                break
            time.sleep(2)
        for d in docs:
            print(f"  {d.status:<10} {d.filename}{'  — ' + d.error if d.error else ''}")

        print("\nDemo logins (password: %s)" % PASSWORD)
        for (name, email, _), org_id in zip(ORGS, org_ids):
            url = assistant_service.assistant_url(assistant_service.get_active_assistant(db, org_id).token)
            print(f"  {name:<24} {email:<28} assistant: {url}")


if __name__ == "__main__":
    main()
