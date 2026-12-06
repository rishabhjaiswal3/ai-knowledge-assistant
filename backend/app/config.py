from pydantic_settings import BaseSettings, SettingsConfigDict


# In the Settings class, add model_config = SettingsConfigDict(env_file=".env")
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "AI Knowledge Assistant"
    debug: bool = False
    frontend_urls: list[str] = ["http://localhost:5173"]
    database_url: str

settings = Settings()