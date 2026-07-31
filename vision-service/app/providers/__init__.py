from __future__ import annotations

from functools import cache

from app.config import settings
from app.core.exceptions import ValidationError
from app.core.logging import get_logger
from app.providers.base import (
    Detection,
    ObjectDetectorProvider,
    VisionLanguageProvider,
)

logger = get_logger(__name__)

# =====================================================
# Provider factories
# =====================================================
# Design mirrors the main app's `create_llm()` (app/llm/providers.py) and
# observability setup: settings-driven selection, concrete SDK details never
# leak past this module. Naya provider add karna ho to bas yahan ek branch
# add karo — routers/service kabhi nahi badalte.
#
# Providers cached hain (@lru_cache) — describe/analyze/detect har request pe
# naya client/model object na banaye. OpenAI provider ke andar bhi AsyncOpenAI
# singleton hai; local provider model ko loader ke @lru_cache se leta hai.


@cache
def get_vlm_provider(name: str) -> VisionLanguageProvider:
    """
    Vision-Language provider (describe/analyze) resolve karta hai.
    Abhi sirf "openai" supported hai — local grounding VLM captioning ke
    liye tuned nahi (woh detection specialist hai), isliye describe/analyze
    OpenAI se hi karwate hain.
    """
    key = name.lower()

    if key == "openai":
        from app.providers.openai_vision import OpenAIVisionProvider

        return OpenAIVisionProvider()

    raise ValidationError(
        f"Unsupported vision-language provider: '{name}' (supported: openai)"
    )


@cache
def get_detector_provider(name: str) -> ObjectDetectorProvider:
    """
    Object detector provider (detect / locate-anything) resolve karta hai.

    - "openai"   → OpenAIVisionProvider (VLM se structured JSON boxes)
    - "local"    → LocalDetectorProvider (NVIDIA LocateAnything-3B on-device)
    - "hf_space" → HFSpaceDetectorProvider (NVIDIA LocateAnything on HF A100)
    """
    key = name.lower()

    if key == "openai":
        from app.providers.openai_vision import OpenAIVisionProvider

        return OpenAIVisionProvider()

    if key == "local":
        from app.providers.locate_anything import LocalDetectorProvider

        return LocalDetectorProvider()

    if key == "hf_space":
        from app.providers.hf_space import HFSpaceDetectorProvider

        return HFSpaceDetectorProvider()

    raise ValidationError(
        f"Unsupported detector provider: '{name}' "
        "(supported: openai, local, hf_space)"
    )


# ── Convenience resolvers bound to configured defaults ────────────────────
def default_describe_provider() -> VisionLanguageProvider:
    return get_vlm_provider(settings.vision_describe_provider)


def default_analyze_provider() -> VisionLanguageProvider:
    return get_vlm_provider(settings.vision_analyze_provider)


def default_detector_provider() -> ObjectDetectorProvider:
    return get_detector_provider(settings.vision_detect_provider)


__all__ = [
    "Detection",
    "ObjectDetectorProvider",
    "VisionLanguageProvider",
    "default_analyze_provider",
    "default_describe_provider",
    "default_detector_provider",
    "get_detector_provider",
    "get_vlm_provider",
]
