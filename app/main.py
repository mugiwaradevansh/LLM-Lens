
from contextlib import asynccontextmanager

import httpx

from fastapi import FastAPI

from app.config import get_settings
from app.routers.chat import router as chat_router
from app.services.llm_client import LLMClient


@asynccontextmanager
async def lifespan(app: FastAPI):

    settings = get_settings()

    async with httpx.AsyncClient(
        timeout=settings.request_timeout
    ) as http_client:

        app.state.llm_client = LLMClient(
            http_client,
            settings
        )

        yield


app = FastAPI(
    title="LLM Lens API",
    description="LLM experimentation and observability playground",
    version="0.1.0",
    lifespan=lifespan
)


@app.get("/health", tags=["Health"])
async def health_check():

    return {
        "status": "healthy",
        "service": "llm-lens",
        "version": "0.1.0"
    }


app.include_router(chat_router)
