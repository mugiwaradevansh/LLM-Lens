import asyncio
from time import perf_counter

from fastapi import APIRouter, Depends

from app.dependencies import get_llm_client, require_api_key
from app.schemas import ChatRequest, CompareRequest, CompareResponse, CompareResult
from app.services.errors import describe_error
from app.services.llm_client import LLMClient, LLMError, UnsupportedModelError

router = APIRouter(tags=["Compare"], dependencies=[Depends(require_api_key)])


@router.post("/compare", response_model=CompareResponse)
async def compare(
    request: CompareRequest,
    llm_client: LLMClient = Depends(get_llm_client),
) -> CompareResponse:
    request_a, request_b = request.to_chat_requests()
    started = perf_counter()

    async def run_one(chat_request: ChatRequest) -> CompareResult:
        try:
            response = await llm_client.chat(chat_request, endpoint="/compare")
            return CompareResult(response=response)
        except (LLMError, UnsupportedModelError) as exc:
            return CompareResult(error=describe_error(exc))

    result_a, result_b = await asyncio.gather(
        run_one(request_a), run_one(request_b)
    )
    return CompareResponse(
        a=result_a, b=result_b,
        elapsed_ms=round((perf_counter() - started) * 1000, 2),
    )
