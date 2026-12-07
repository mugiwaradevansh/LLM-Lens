from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_MODELS = ("gpt-6-luna", "gpt-4o-mini")


class Settings(BaseSettings):
    openai_api_key: SecretStr = SecretStr("")
    app_api_key: SecretStr = Field(min_length=1)
    openai_model: str = "gpt-6-luna"
    request_timeout: float = Field(default=60, gt=0, le=120)
    demo_mode: bool = False
    cors_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:5173", "http://127.0.0.1:5173"
    ])

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8-sig", extra="ignore",
        hide_input_in_errors=True
    )

    @model_validator(mode="after")
    def validate_config(self):
        app_key = self.app_api_key.get_secret_value()
        if not app_key.strip():
            raise ValueError("APP_API_KEY cannot be blank")
        if self.openai_model not in SUPPORTED_MODELS:
            raise ValueError("OPENAI_MODEL is not supported")
        if not self.demo_mode:
            if len(app_key) < 16 or app_key == "demo-local-key":
                raise ValueError("Live mode requires a private APP_API_KEY of at least 16 characters")
            if not self.openai_api_key.get_secret_value().strip():
                raise ValueError("OPENAI_API_KEY is required in live mode")
        if "*" in self.cors_origins:
            raise ValueError("Specify explicit CORS origins")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
