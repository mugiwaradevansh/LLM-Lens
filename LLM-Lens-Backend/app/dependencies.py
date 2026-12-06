import secrets

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from app.config import Settings
from app.services.llm_client import LLMClient

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def require_api_key(
    api_key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_app_settings),
) -> None:
    expected = settings.app_api_key.get_secret_value()
    if api_key is None or not secrets.compare_digest(
        api_key.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401, detail="Missing or invalid API key",
            headers={"WWW-Authenticate": "APIKey"},
        )


def get_llm_client(request: Request) -> LLMClient:
    return request.app.state.llm_client
