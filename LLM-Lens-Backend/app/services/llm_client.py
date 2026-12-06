import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import aclosing

import httpx

from app.config import Settings, SUPPORTED_MODELS
from app.schemas import ChatRequest, ChatResponse, RequestInspector
from app.services.metrics import RequestTrace, build_metrics

OPENAI_URL = "https://api.openai.com/v1/chat/completions"


class LLMError(Exception):
    def __init__(self, message: str, provider_status: int | None = None):
        super().__init__(message)
        self.provider_status = provider_status


class LLMTimeoutError(LLMError):
    pass


class UnsupportedModelError(ValueError):
    pass


async def iter_sse_data(response: httpx.Response) -> AsyncIterator[str]:
    """Read complete SSE events; a network read need not equal an event."""
    data_lines: list[str] = []
    async for line in response.aiter_lines():
        if line == "":
            if data_lines:
                yield "\n".join(data_lines)
                data_lines.clear()
        elif line.startswith("data:"):
            value = line[5:]
            data_lines.append(value[1:] if value.startswith(" ") else value)
    # An event lacking its terminating blank line is incomplete.


class LLMClient:
    def __init__(self, http_client: httpx.AsyncClient, settings: Settings):
        self.http_client = http_client
        self.settings = settings

    def _build_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.openai_api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }

    def _build_payload(self, request: ChatRequest, *, stream: bool = False) -> dict:
        model = request.model or self.settings.openai_model
        if model not in SUPPORTED_MODELS:
            raise UnsupportedModelError("Unsupported model selected")

        payload = {
            "model": model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "max_completion_tokens": request.max_output_tokens,
            "stream": stream,
        }
        if model == "gpt-6-luna":
            payload["reasoning_effort"] = "none"
        if stream:
            payload["stream_options"] = {"include_usage": True}
        return payload

    def _make_response(
        self, *, reply: str, model: str, usage: dict | None,
        trace: RequestTrace, payload: dict, endpoint: str,
        ttft: float | None = None, finish_reason: str | None = None
    ) -> ChatResponse:
        if not isinstance(reply, str) or not reply.strip():
            raise LLMError("Provider returned no text")
        trace.mark("response_completed")
        demo = self.settings.demo_mode
        return ChatResponse(
            reply=reply,
            model_used=model,
            metrics=build_metrics(usage, trace.elapsed_ms(), ttft),
            mode="demo" if demo else "live",
            finish_reason=finish_reason,
            inspector=RequestInspector(
                request_id=trace.request_id,
                endpoint=endpoint,
                provider="local-demo" if demo else "OpenAI",
                mode="demo" if demo else "live",
                # Only the caller's request data, never credentials or headers.
                payload=payload,
                status_code=None if demo else 200,
                trace=trace.events,
            ),
        )

    @staticmethod
    def _demo_reply(payload: dict) -> str:
        prompt = next(
            msg["content"] for msg in reversed(payload["messages"])
            if msg["role"] == "user"
        )
        if payload["temperature"] <= 0.3:
            return (
                "Demo response — concise configuration. "
                f"Your latest prompt was: {prompt[:180]}"
            )
        return (
            "Demo response — exploratory configuration. "
            f"Let's explore your prompt: {prompt[:180]}. "
            "Live mode connects to the configured language model."
        )

    async def chat(self, request: ChatRequest, *, endpoint: str = "/chat") -> ChatResponse:
        trace = RequestTrace()
        payload = self._build_payload(request)
        trace.mark("payload_prepared")

        if self.settings.demo_mode:
            trace.mark("demo_started")
            await asyncio.sleep(0.12)
            return self._make_response(
                reply=self._demo_reply(payload), model=payload["model"],
                usage=None, trace=trace, payload=payload, endpoint=endpoint,
                finish_reason="stop"
            )

        try:
            trace.mark("provider_request_started")
            response = await self.http_client.post(
                OPENAI_URL, headers=self._build_headers(), json=payload
            )
            response.raise_for_status()
            trace.mark("provider_response_received")
            data = response.json()
            choice = data["choices"][0]
            return self._make_response(
                reply=choice["message"]["content"], model=data["model"],
                usage=data.get("usage"), trace=trace, payload=payload,
                endpoint=endpoint, finish_reason=choice.get("finish_reason")
            )
        except httpx.TimeoutException:
            raise LLMTimeoutError("OpenAI request timed out") from None
        except httpx.HTTPStatusError as exc:
            raise LLMError("OpenAI request failed", exc.response.status_code) from None
        except httpx.RequestError:
            raise LLMError("Could not communicate with OpenAI") from None
        except (KeyError, IndexError, TypeError, AttributeError, ValueError):
            raise LLMError("OpenAI returned an unexpected response") from None

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[dict]:
        """Yield delta events, then one done event containing ChatResponse."""
        trace = RequestTrace()
        payload = self._build_payload(request, stream=True)
        trace.mark("payload_prepared")
        parts: list[str] = []
        ttft = None
        usage = None
        model = payload["model"]
        finish_reason = None

        if self.settings.demo_mode:
            trace.mark("demo_started")
            words = self._demo_reply(payload).split(" ")
            for i, word in enumerate(words):
                await asyncio.sleep(0.025)
                text = word if i == 0 else " " + word
                if ttft is None:
                    ttft = trace.mark("first_text_received")
                parts.append(text)
                yield {"type": "delta", "text": text}
            result = self._make_response(
                reply="".join(parts), model=model, usage=None, trace=trace,
                payload=payload, endpoint="/chat/stream", ttft=ttft,
                finish_reason="stop"
            )
            yield {"type": "done", "response": result.model_dump(mode="json")}
            return

        completed = False
        try:
            trace.mark("provider_request_started")
            async with self.http_client.stream(
                "POST", OPENAI_URL, headers=self._build_headers(), json=payload
            ) as response:
                response.raise_for_status()
                trace.mark("provider_headers_received")

                async with aclosing(iter_sse_data(response)) as events:
                    async for event in events:
                        if event == "[DONE]":
                            completed = True
                            break

                        data = json.loads(event)
                        if data.get("error"):
                            raise LLMError("OpenAI returned a stream error")
                        model = data.get("model") or model
                        if data.get("usage") is not None:
                            usage = data["usage"]

                        choices = data.get("choices") or []
                        if not choices:
                            continue
                        choice = choices[0]
                        finish_reason = choice.get("finish_reason") or finish_reason
                        text = (choice.get("delta") or {}).get("content")

                        if text is None or text == "":
                            continue
                        if not isinstance(text, str):
                            raise LLMError("OpenAI returned invalid text")
                        if ttft is None:
                            ttft = trace.mark("first_text_received")
                        parts.append(text)
                        yield {"type": "delta", "text": text}

            if not completed:
                raise LLMError("OpenAI stream ended before completion")

            result = self._make_response(
                reply="".join(parts), model=model, usage=usage,
                trace=trace, payload=payload, endpoint="/chat/stream",
                ttft=ttft, finish_reason=finish_reason
            )
        except httpx.TimeoutException:
            raise LLMTimeoutError("OpenAI stream timed out") from None
        except httpx.HTTPStatusError as exc:
            raise LLMError("OpenAI request failed", exc.response.status_code) from None
        except httpx.RequestError:
            raise LLMError("Could not communicate with OpenAI") from None
        except (KeyError, IndexError, TypeError, AttributeError, ValueError):
            raise LLMError("OpenAI returned an unexpected stream") from None

        yield {"type": "done", "response": result.model_dump(mode="json")}
