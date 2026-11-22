from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    frontend_origin: str = "http://localhost:3000"
    log_level: str = "INFO"
    # 空なら app.services.dictionary の既定（Free Dictionary API）を使う。
    dictionary_api_base_url: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
