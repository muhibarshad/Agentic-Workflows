from __future__ import annotations

from fastapi import APIRouter

from app.config import settings

router = APIRouter(tags=["System"])


@router.get("/health", summary="Liveness + configuration snapshot")
async def health_check() -> dict:
    """
    Simple endpoint yeh check karne ke liye ke service zinda hai aur kaise
    configured hai. Docker/deployment tools + debugging ke liye. Auth-free
    rakha hai (main app ke /health jaisa).

    NOTE: local detector ki availability jaan-boojh kar yahan probe nahi
    karte — woh 3B model load kar deta (health check ko slow + memory-heavy
    bana deta). Sirf configuration report karte hain. Actual availability
    pehli detect request pe (ya warm-start pe) resolve hoti hai.
    """
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "providers": {
            "describe": settings.vision_describe_provider,
            "analyze": settings.vision_analyze_provider,
            "detect": settings.vision_detect_provider,
        },
        "openai_vision_model": settings.openai_vision_model,
        "local_detector_model": settings.local_detector_model,
    }
