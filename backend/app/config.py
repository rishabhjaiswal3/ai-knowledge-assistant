from pydantic_settings import BaseSettings, SettingConfigDic


class Settings(BaseSettings):
    app_name: str = "AI Knowledge Assistant"
    debug: bool = False
    frontend_url: str = "http://localhost:5173"
