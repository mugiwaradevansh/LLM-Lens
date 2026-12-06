from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_llm_client, require_api_key
from app.schemas import ChatRequest, ChatResponse
from app.services.llm_client import (
    LLMClient,
    LLMError,
    LLMTimeoutError,
    UnsupportedModelError
)


router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(require_api_key)]
)
async def chat(
    request: ChatRequest,
    llm_client: LLMClient = Depends(get_llm_client)
) -> ChatResponse:
    try:
        return await llm_client.chat(request)
    except LLMTimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail=str(exc)
        ) from exc
    except UnsupportedModelError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc
    except LLMError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc)
        ) from exc
