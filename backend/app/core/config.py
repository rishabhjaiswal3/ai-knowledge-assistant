from typing import Literal
from pathlib import Path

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


    # Knowledge base limits (from the assignment)
    storage_dir: Path = Path("storage")  # private folder, never served over HTTP
    max_documents_per_org: int = 10
    max_pages_per_pdf: int = 20
    max_file_size_mb: int = 10

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

settings = Settings()