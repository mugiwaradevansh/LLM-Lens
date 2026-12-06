
from unittest.mock import AsyncMock

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.config import get_settings
from app.dependencies import get_llm_client
from app.schemas import ChatResponse, ResponseMetrics

from app.services.llm_client import (
    LLMClient,
    LLMError,
    LLMTimeoutError,
    UnsupportedModelError
)


AUTH_HEADERS = {
    "X-API-Key": "test-app-key"
}


VALID_BODY = {
    "messages": [
        {
            "role": "user",
            "content": "Hello"
        }
    ]
}

@pytest.fixture
def api_client(monkeypatch):

    monkeypatch.setenv(
        "OPENAI_API_KEY", "fake-openai-key"
    )

    monkeypatch.setenv(
        "APP_API_KEY", "test-app-key"
    )

    monkeypatch.setenv(
        "OPENAI_MODEL", "gpt-6-luna"
    )

    monkeypatch.setenv(
        "REQUEST_TIMEOUT", "10"
    )

    get_settings.cache_clear()

    mock_llm = AsyncMock(spec=LLMClient)

    mock_llm.chat.return_value = ChatResponse(
        reply="Hello there!",
        model_used="gpt-6-luna",

        metrics=ResponseMetrics(
            input_tokens=10,
            output_tokens=5,
            total_tokens=15,
            latency_ms=100.0
        )
    )

    app.dependency_overrides[get_llm_client] = (
        lambda: mock_llm
    )

    try:

        with TestClient(app) as client:
            yield client, mock_llm

    finally:

        app.dependency_overrides.clear()

        get_settings.cache_clear()

def test_health_check(api_client):

    client, mock_llm = api_client

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "llm-lens"

    mock_llm.chat.assert_not_awaited()

def test_valid_chat(api_client):

    client, mock_llm = api_client

    response = client.post(
        "/chat",
        headers=AUTH_HEADERS,
        json=VALID_BODY
    )

    assert response.status_code == 200

    data = response.json()

    assert data["reply"] == "Hello there!"
    assert data["model_used"] == "gpt-6-luna"
    assert data["metrics"]["total_tokens"] == 15
    assert data["metrics"]["latency_ms"] == 100.0

    mock_llm.chat.assert_awaited_once()

def test_invalid_chat(api_client):

    client, mock_llm = api_client

    response = client.post(
        "/chat",
        headers=AUTH_HEADERS,
        json={
            "messages": []
        }
    )

    assert response.status_code == 422

    mock_llm.chat.assert_not_awaited()

@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-API-Key": "wrong-key"}
    ]
)
def test_unauthorized_chat(api_client, headers):

    client, mock_llm = api_client

    response = client.post(
        "/chat",
        headers=headers,
        json=VALID_BODY
    )

    assert response.status_code == 401

    assert response.json()["detail"] == (
        "Missing or invalid API key"
    )

    mock_llm.chat.assert_not_awaited()

@pytest.mark.parametrize(
    "error, expected_status",
    [
        (
            LLMError("Provider returned an error", 429),
            502
        ),
        (
            LLMTimeoutError("Provider timed out"),
            504
        ),
        (
            UnsupportedModelError("Unsupported model"),
            422
        )
    ]
)
def test_chat_errors(
    api_client,
    error,
    expected_status
):

    client, mock_llm = api_client

    mock_llm.chat.side_effect = error

    response = client.post(
        "/chat",
        headers=AUTH_HEADERS,
        json=VALID_BODY
    )

    assert response.status_code == expected_status

    mock_llm.chat.assert_awaited_once()
