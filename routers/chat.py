
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_llm_client, require_api_key
from app.schemas import ChatRequest, ChatResponse

from app.services.llm_client import (
    LLMClient,
    LLMError,
    LLMTimeoutError,
    UnsupportedModelError
)


router = APIRouter(
    tags=["Chat"],
    dependencies=[Depends(require_api_key)]
)


@router.post(
    "/chat",
    response_model=ChatResponse
)
async def chat(
    request: ChatRequest,
    llm_client: LLMClient = Depends(get_llm_client)
) -> ChatResponse:

    try:

        response = await llm_client.chat(request)

        return response

    except UnsupportedModelError:
        raise HTTPException(
            status_code=422,
            detail="Unsupported model selected"
        ) from None

    except LLMTimeoutError:
        raise HTTPException(
            status_code=504,
            detail="AI provider timed out"
        ) from None

    except LLMError:
        raise HTTPException(
            status_code=502,
            detail="AI provider request failed"
        ) from None
