from typing import Literal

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

settings = Settings()