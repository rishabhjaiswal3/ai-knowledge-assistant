from typing import Literal
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "AI Knowledge Assistant"
    debug: bool = False
    frontend_urls: list[str] = ["http://localhost:5173"]
    database_url: str
    jwt_secret: str
    jwt_expire_minutes: int = 60
    cookie_secure: bool = False  # set True in production (HTTPS only)
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"


    # Base URL of the frontend; assistant links are <public_app_url>/a/<token>
    public_app_url: str = "http://localhost:5173"

    # Knowledge base limits (from the assignment)
    storage_dir: Path = Path("storage")  # private folder, never served over HTTP
    storage_backend: Literal["local", "s3"] = "local"
    s3_bucket: str
    aws_region: str = "us-east-1"
    aws_profile: str | None = None  # optional: a profile from ~/.aws/credentials
    # Optional static keys (local dev / non-AWS hosts). Leave empty on AWS: the IAM role is used.
    aws_access_key_id: str | None = None
    aws_secret_access_key: SecretStr | None = None
    # Bedrock (same embedding model as the ingest Lambda — must match chunks.embedding)
    embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    embedding_dimensions: int = 1024
    max_question_chars: int = 1000
    # LLM on Bedrock (US cross-region inference profile). Amazon Nova 2 Lite works on any account;
    # Claude (e.g. us.anthropic.claude-haiku-4-5-20251001-v1:0) needs the Anthropic use-case form first.
    llm_model_id: str = "us.amazon.nova-2-lite-v1:0"
    llm_timeout_seconds: int = 30
    # Relevance gate: below this cosine similarity the knowledge base "doesn't contain" the answer
    min_relevance_similarity: float = 0.15
    # Abuse / cost limits for the public assistant
    ask_rate_limit_per_minute: int = 15  # per assistant token + visitor IP
    ask_daily_limit_per_org: int = 300
    max_retrieve_k: int = 20

    max_documents_per_org: int = 10
    max_pages_per_pdf: int = 20
    max_file_size_mb: int = 10

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

settings = Settings()