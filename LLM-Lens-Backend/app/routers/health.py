from fastapi import APIRouter, Depends, Response

from app.config import Settings, SUPPORTED_MODELS
from app.dependencies import get_app_settings, require_api_key

router = APIRouter(tags=["Health"])


@router.get("/auth/check", status_code=204, dependencies=[Depends(require_api_key)])
async def check_app_key():
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get("/health")
async def health(settings: Settings = Depends(get_app_settings)):
    return {
        "status": "healthy",
        "service": "llm-lens",
        "version": "0.1.0",
        "mode": "demo" if settings.demo_mode else "live",
    }


@router.get("/models")
async def models(settings: Settings = Depends(get_app_settings)):
    return {
        "default_model": settings.openai_model,
        "models": [
            {"id": model, "name": model, "supports_temperature": True}
            for model in SUPPORTED_MODELS
        ],
        "mode": "demo" if settings.demo_mode else "live",
    }
