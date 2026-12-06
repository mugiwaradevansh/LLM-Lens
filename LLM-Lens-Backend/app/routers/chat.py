import json
from contextlib import aclosing

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.dependencies import get_llm_client, require_api_key
from app.schemas import ChatRequest, ChatResponse
from app.services.errors import describe_error
from app.services.llm_client import LLMClient, LLMError, UnsupportedModelError

router = APIRouter(tags=["Chat"], dependencies=[Depends(require_api_key)])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    llm_client: LLMClient = Depends(get_llm_client),
) -> ChatResponse:
    try:
        return await llm_client.chat(request)
    except (LLMError, UnsupportedModelError) as exc:
        error = describe_error(exc)
        raise HTTPException(error.status_code, detail=error.message) from None


def encode_sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post(
    "/chat/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream_chat(
    request: ChatRequest,
    llm_client: LLMClient = Depends(get_llm_client),
):
    async def events():
        try:
            async with aclosing(llm_client.stream_chat(request)) as stream:
                async for event in stream:
                    yield encode_sse(event)
        except (LLMError, UnsupportedModelError) as exc:
            error = describe_error(exc)
            # After headers are sent, HTTP 200 cannot change. End with an error event.
            yield encode_sse({"type": "error", "error": error.model_dump()})

    return StreamingResponse(
        events(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
