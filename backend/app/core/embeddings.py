"""Query embeddings with Bedrock Titan V2 — the same model the ingest Lambda uses for chunks."""
import json
import logging
from functools import lru_cache

from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core import aws
from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


@lru_cache
def _bedrock():
    return aws.session().client(
        "bedrock-runtime",
        config=Config(
            retries={"max_attempts": 4, "mode": "adaptive"},
            connect_timeout=5,
            read_timeout=20,
        ),
    )


def embed_query(text: str) -> list[float]:
    try:
        response = _bedrock().invoke_model(
            modelId=settings.embedding_model_id,
            body=json.dumps(
                {"inputText": text, "dimensions": settings.embedding_dimensions, "normalize": True}
            ),
        )
        return json.loads(response["body"].read())["embedding"]
    except (ClientError, BotoCoreError) as exc:
        logger.exception("Embedding request failed")
        raise ServiceUnavailableError("Search is temporarily unavailable. Please try again.") from exc
