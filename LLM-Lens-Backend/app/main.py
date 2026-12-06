from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.routers.chat import router as chat_router
from app.routers.compare import router as compare_router
from app.routers.health import router as health_router
from app.services.llm_client import LLMClient


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    # Load settings when the server starts, not when the module is imported.
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        config = settings if settings is not None else get_settings()
        app.state.settings = config
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(config.request_timeout),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            transport=transport,
            trust_env=not config.demo_mode,
        ) as http_client:
            app.state.llm_client = LLMClient(http_client, config)
            yield

    app = FastAPI(
        title="LLM Lens API",
        description="LLM experimentation and observability playground",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Delay CORS initialization until settings have been loaded at startup.
    app.add_middleware(
        ConfiguredCORS,
        initial_settings=settings,
    )

    app.include_router(health_router)
    app.include_router(chat_router)
    app.include_router(compare_router)
    return app


class ConfiguredCORS:
    """Build the CORS wrapper once when the first HTTP request arrives."""

    def __init__(self, app, initial_settings=None):
        self.app = app
        self.initial_settings = initial_settings
        self.cors = None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if self.cors is None:
            config = self.initial_settings if self.initial_settings is not None else scope["app"].state.settings
            self.cors = CORSMiddleware(
                self.app,
                allow_origins=config.cors_origins,
                allow_credentials=False,
                allow_methods=["GET", "POST"],
                allow_headers=["Content-Type", "X-API-Key"],
            )
        await self.cors(scope, receive, send)


app = create_app()
