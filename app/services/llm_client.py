from time import perf_counter

import httpx

from app.config import Settings
from app.schemas import ChatRequest, ChatResponse, ResponseMetrics

OPENAI_URL = "https://api.openai.com/v1/chat/completions"

SUPPORTED_MODELS = {"gpt-6-luna", "gpt-4o-mini"}


class LLMError(Exception):
    def __init__(self, message: str, provider_status: int | None = None):
        super().__init__(message)
        self.provider_status = provider_status


class LLMTimeoutError(LLMError):
    pass


class UnsupportedModelError(ValueError):
    pass


class LLMClient:

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings
    ):
        self.http_client = http_client
        self.settings = settings

    def _build_headers(self) -> dict[str,str]:

        return {
            "Authorization":(
                f"Bearer {self.settings.openai_api_key.get_secret_value()}"
            ),
            "Content-Type":"application/json"
        }
    def _build_payload(self,request: ChatRequest) ->dict:
        model = request.model or self.settings.openai_model

        if model not in SUPPORTED_MODELS:
            raise UnsupportedModelError(
            "Unsupported model selected"
         )

        payload = {
            "model": model,
            "messages": [
                message.model_dump()
                for message in request.messages
            ],
            "temperature": request.temperature,
            "max_completion_tokens": request.max_output_tokens,
            "stream":False
        }

        if model == "gpt-6-luna":
            payload["reasoning_effort"] ="none"

        return payload


    async def chat(
        self,
        request: ChatRequest
    ) -> ChatResponse:

        headers = self._build_headers()
        payload = self._build_payload(request)

        start = perf_counter()

        try:
            response = await self.http_client.post(
                OPENAI_URL,
                headers=headers,
                json=payload
            )

            response.raise_for_status()

        except httpx.TimeoutException:
            raise LLMTimeoutError(
                "OpenAI request timed out"
            ) from None

        except httpx.HTTPStatusError as exc:

            status = exc.response.status_code

            raise LLMError(
                f"OpenAI returned HTTP {status}",
                provider_status=status
            ) from None

        except httpx.RequestError:
            raise LLMError(
                "Could not communicate with OpenAI"
            ) from None

        latency_ms = (perf_counter() - start) * 1000

        return self._parse_response(
            response,
            latency_ms
        )

    
    def _parse_response(
        self,
        response: httpx.Response,
        latency_ms: float
    ) -> ChatResponse:

        try:
            data = response.json()

            reply = data["choices"][0]["message"]["content"]

            if not isinstance(reply, str) or not reply.strip():
                raise ValueError("No text returned")

            usage = data.get("usage") or {}

            return ChatResponse(
                reply=reply,
                model_used=data["model"],

                metrics=ResponseMetrics(
                    input_tokens=usage.get("prompt_tokens"),
                    output_tokens=usage.get("completion_tokens"),
                    total_tokens=usage.get("total_tokens"),
                    latency_ms=round(latency_ms, 2)
                )
            )

        except (
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
            ValueError
        ):
            raise LLMError(
                "OpenAI returned an unexpected response"
            ) from None

