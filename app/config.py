from functools import lru_cache

from pydantic import Field,SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    openai_api_key: SecretStr = Field(min_length=1)
    app_api_key: SecretStr = Field(min_length=1)

    openai_model: str = Field(min_length=1)

    request_timeout: float =Field(
        default=60.0,
        gt=0,
        le=120
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8"
    )

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()