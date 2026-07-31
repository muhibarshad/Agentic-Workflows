from __future__ import annotations

from app.config import settings
from app.core.logging import get_logger
from app.preprocessing.image import LoadedImage
from app.providers import (
    default_analyze_provider,
    default_describe_provider,
    default_detector_provider,
)
from app.schemas.analyze import AnalyzeResponse
from app.schemas.describe import DescribeResponse
from app.schemas.detect import DetectionOut, DetectResponse, ImageSize

logger = get_logger(__name__)


class VisionService:
    """
    Vision vertical ka business logic ek jagah — bilkul main app ke
    ChatService/CrawlService jaisa. Routers sirf isay call karte hain;
    provider/model ki koi bhi machinery service ke bahar leak nahi hoti.

    Har method ek pehle se load+validate ho chuki `LoadedImage` leti hai
    (preprocessing router mein hoti hai), sahi provider resolve karti hai,
    aur response schema mein map karti hai.
    """

    # ── Describe ──────────────────────────────────────────────────────
    async def describe(
        self, image: LoadedImage, prompt: str | None = None
    ) -> DescribeResponse:
        provider = default_describe_provider()
        description = await provider.describe(image, prompt)

        logger.info(f"Image described via '{provider.name}'")
        return DescribeResponse(
            description=description,
            provider=provider.name,
            model=settings.openai_vision_model,
        )

    # ── Analyze (visual QA) ───────────────────────────────────────────
    async def analyze(self, image: LoadedImage, question: str) -> AnalyzeResponse:
        provider = default_analyze_provider()
        answer = await provider.analyze(image, question)

        logger.info(f"Image analyzed via '{provider.name}'")
        return AnalyzeResponse(
            answer=answer,
            provider=provider.name,
            model=settings.openai_vision_model,
        )

    # ── Detect (locate anything) ──────────────────────────────────────
    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float | None = None,
    ) -> DetectResponse:
        provider = default_detector_provider()
        effective_threshold = (
            threshold if threshold is not None else settings.detection_threshold
        )

        detections = await provider.detect(image, labels, effective_threshold)

        logger.info(
            f"Detected {len(detections)} object(s) via '{provider.name}' "
            f"for labels={labels}"
        )
        return DetectResponse(
            detections=[
                DetectionOut(
                    label=d.label,
                    confidence=d.confidence,
                    box=d.box,
                )
                for d in detections
            ],
            count=len(detections),
            provider=provider.name,
            image_size=ImageSize(width=image.width, height=image.height),
        )
