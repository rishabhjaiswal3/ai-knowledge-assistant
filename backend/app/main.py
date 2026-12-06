import logging

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import admin, ask, assistant, auth, classify, documents, search
from app.core.config import settings
from app.core.exceptions import AppError, AuthenticationError

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

UNEXPECTED_ERROR = "Something went wrong. Please try again."

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Warm up so the first visitor question isn't slow: classifier, AWS clients, DB pool."""
    from sqlalchemy import text

    from app.ai import classifier
    from app.core import embeddings, llm
    from app.db.session import engine

    try:
        classifier._model()
        embeddings._bedrock()
        llm._client()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        logging.getLogger(__name__).exception("Warm-up failed (the app still starts)")
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_urls,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    """Turn domain errors from services into {"detail": "..."} responses."""
    headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, AuthenticationError) else None
    return JSONResponse(
        status_code=exc.status_code, content={"detail": exc.message}, headers=headers
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Never leak a stack trace to the client; log it instead."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": UNEXPECTED_ERROR})


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(documents.router)
app.include_router(search.router)
app.include_router(assistant.admin_router)
app.include_router(assistant.public_router)
app.include_router(classify.router)
app.include_router(ask.router)

@app.get("/api/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}