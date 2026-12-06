
import secrets

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings
from app.services.llm_client import LLMClient


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


def require_api_key(
    api_key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_settings)
) -> None:

    expected_key = settings.app_api_key.get_secret_value()

    if api_key is None or not secrets.compare_digest(
        api_key.encode("utf-8"),
        expected_key.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid API key",
            headers={"WWW-Authenticate": "APIKey"}
        )

def get_llm_client(request: Request) -> LLMClient:

    return request.app.state.llm_client
