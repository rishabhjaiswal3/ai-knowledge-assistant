from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, pool_size=5, max_overflow=5)


@event.listens_for(engine, "connect")
def _on_connect(dbapi_conn, _record):
    # pgvector 0.8: keep scanning the HNSW index until enough rows pass the org_id filter.
    with dbapi_conn.cursor() as cur:
        cur.execute("SET hnsw.iterative_scan = relaxed_order")
    dbapi_conn.commit()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
