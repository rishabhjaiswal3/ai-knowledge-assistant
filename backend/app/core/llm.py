"""Claude on Bedrock (Converse API). Structured output via a forced tool call → validated JSON.

The model is only given text we put in the prompt: no tools that touch data, no database,
no secrets. Even a successful prompt injection can only change the wording of one answer.
"""
import logging
from dataclasses import dataclass
from functools import lru_cache

from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core import aws
from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass
class LlmResult:
    data: dict
    input_tokens: int
    output_tokens: int


@lru_cache
def _client():
    return aws.session().client(
        "bedrock-runtime",
        config=Config(
            retries={"max_attempts": 4, "mode": "adaptive"},
            connect_timeout=5,
            read_timeout=settings.llm_timeout_seconds,
        ),
    )


def call_tool(
    *,
    system: str,
    user: str,
    tool_name: str,
    tool_description: str,
    schema: dict,
    max_tokens: int = 1024,
) -> LlmResult:
    """Ask Claude to answer ONLY by calling `tool_name` with arguments matching `schema`."""
    try:
        response = _client().converse(
            modelId=settings.llm_model_id,
            system=[{"text": system}],
            messages=[{"role": "user", "content": [{"text": user}]}],
            inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
            toolConfig={
                "tools": [
                    {
                        "toolSpec": {
                            "name": tool_name,
                            "description": tool_description,
                            "inputSchema": {"json": schema},
                        }
                    }
                ],
                "toolChoice": {"tool": {"name": tool_name}},
            },
        )
    except (ClientError, BotoCoreError) as exc:
        logger.exception("LLM call failed (%s)", tool_name)
        raise ServiceUnavailableError("The assistant is temporarily unavailable. Please try again.") from exc

    for block in response["output"]["message"]["content"]:
        if "toolUse" in block:
            usage = response.get("usage", {})
            return LlmResult(block["toolUse"]["input"], usage.get("inputTokens", 0), usage.get("outputTokens", 0))
    logger.error("LLM returned no tool call (%s)", tool_name)
    raise ServiceUnavailableError("The assistant is temporarily unavailable. Please try again.")
