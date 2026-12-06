
import asyncio
import json

import httpx

from app.config import Settings
from app.schemas import ChatRequest
from app.services.llm_client import LLMClient


def test_chat_success():

    def fake_openai(
        request: httpx.Request
    ) -> httpx.Response:

        payload = json.loads(request.content)

        assert request.headers["Authorization"] == "Bearer fake-key"

        assert payload["messages"][0]["content"] == "Hello"

        assert payload["reasoning_effort"] == "none"

        assert payload["max_completion_tokens"] == 512

        return httpx.Response(
            200,
            json={
                "model": "gpt-6-luna",

                "choices": [
                    {
                        "message": {
                            "content": "Hello there!"
                        }
                    }
                ],

                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 5,
                    "total_tokens": 15
                }
            }
        )

    async def run():

        settings = Settings(
            openai_api_key="fake-key",
            app_api_key="fake-app-key",
            openai_model="gpt-6-luna",
            _env_file=None
        )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(fake_openai),
            timeout=settings.request_timeout
        ) as http_client:

            client = LLMClient(
                http_client,
                settings
            )

            result = await client.chat(
                ChatRequest(
                    messages=[
                        {
                            "role": "user",
                            "content": "Hello"
                        }
                    ]
                )
            )

            assert result.reply == "Hello there!"
            assert result.metrics.total_tokens == 15
            assert result.metrics.time_to_first_token_ms is None
            assert result.metrics.latency_ms >= 0

    asyncio.run(run())
