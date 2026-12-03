from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# インターネットに出す環境。ログインの設定が無いまま起動させない。
PUBLIC_ENVS = ("stg", "prod")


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
    # どこで動いているか。local（手元）/ test（pytest）/ stg / prod。
    app_env: Literal["local", "test", "stg", "prod"] = "local"
    # Neon Auth の Auth URL（例: https://ep-xxx.neonauth.<地域>.aws.neon.tech/neondb/auth）。
    # API はここから公開鍵（JWKS）を取り、ログインの通行証（JWT）を確かめる。
    # 空だと、どの通行証も確かめられないので、ログインが要る API はすべて 401 になる。
    neon_auth_base_url: str = ""
    # 字幕のカタカナを作る AI（Groq、issue #49）。キーが空なら AI を使う機能だけが止まり、ほかは動く。
    groq_api_key: str = ""
    # Groq のモデル名は「提供元/名前」の形（2026-11-23 に /models で確かめた）。
    groq_model: str = "openai/gpt-oss-120b"
    # 1 日に AI を呼ぶ回数の上限（FR-012）。Groq の無料枠（1 日 1,000 回）より少し低くする。
    groq_daily_request_limit: int = 800
    # YouTube に字幕の取得を断られたときに代わりに頼む Supadata のキー（issue #54）。
    # 空なら頼まず、今までどおり「接続が制限されています」を返す。手元は断られないので、無くてもよい。
    supadata_api_key: str = ""

    @model_validator(mode="after")
    def _require_auth_in_public_envs(self) -> "Settings":
        # stg / prod で Auth URL が無いと、誰もログインできない。気づかずに公開しないよう、起動で止める。
        if self.app_env in PUBLIC_ENVS and not self.neon_auth_base_url.strip():
            raise ValueError(f"APP_ENV={self.app_env} では NEON_AUTH_BASE_URL が必要です。")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
