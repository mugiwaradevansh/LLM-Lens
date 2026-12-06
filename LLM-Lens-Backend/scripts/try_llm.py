import asyncio

import httpx

from app.config import get_settings
from app.schemas import ChatRequest
from app.services.llm_client import LLMClient, LLMError


async def main():
    settings = get_settings()
    async with httpx.AsyncClient(timeout=settings.request_timeout) as http_client:
        client = LLMClient(http_client, settings)
        request = ChatRequest(
            messages=[{"role": "user", "content": "Explain FastAPI in two sentences."}],
            max_output_tokens=256,
        )
        try:
            response = await client.chat(request)
            print(response.model_dump_json(indent=2))
        except LLMError as exc:
            print(f"Error: {exc}")
            raise SystemExit(1) from None


if __name__ == "__main__":
    asyncio.run(main())
