from __future__ import annotations

from platform_observability import get_tracer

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

_MAX_TRACE_TEXT = 500


def _truncate(text: str, limit: int = _MAX_TRACE_TEXT) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "..."


class VisionService:
    """
    Vision vertical ka business logic ek jagah — bilkul main app ke
    ChatService/CrawlService jaisa. Routers sirf isay call karte hain;
    provider/model ki koi bhi machinery service ke bahar leak nahi hoti.

    Har method ek pehle se load+validate ho chuki `LoadedImage` leti hai
    (preprocessing router mein hoti hai), sahi provider resolve karti hai,
    aur response schema mein map karti hai.

    Langfuse tracing (shared platform_observability) soft-fail hai — missing
    keys ya provider errors request ko kabhi nahi giraate. Image bytes kabhi
    Langfuse ko nahi bhejte.
    """

    # ── Describe ──────────────────────────────────────────────────────
    async def describe(
        self,
        image: LoadedImage,
        prompt: str | None = None,
        *,
        enable_trace: bool = True,
    ) -> DescribeResponse:
        tracer = get_tracer() if enable_trace else None
        trace = None
        if tracer:
            try:
                trace = tracer.start_trace(
                    name="vision_describe",
                    input={
                        "prompt": _truncate(prompt) if prompt else None,
                        "image_size": {"width": image.width, "height": image.height},
                    },
                )
            except Exception:
                logger.exception("Failed to start Langfuse trace (describe)")
                trace = None

        try:
            provider = default_describe_provider()
            description = await provider.describe(image, prompt)

            logger.info(f"Image described via '{provider.name}'")
            result = DescribeResponse(
                description=description,
                provider=provider.name,
                model=settings.openai_vision_model,
            )

            if tracer and trace:
                try:
                    if provider.name == "openai":
                        tracer.trace_llm_call(
                            trace=trace,
                            name="vision_describe_llm",
                            model=settings.openai_vision_model,
                            input_messages=[
                                {
                                    "role": "user",
                                    "content": _truncate(prompt)
                                    if prompt
                                    else "(default describe)",
                                }
                            ],
                            output=_truncate(description),
                        )
                    tracer.end_trace(trace, output=_truncate(description))
                except Exception:
                    logger.exception("Failed to end Langfuse trace (describe)")

            return result
        except Exception:
            if tracer and trace:
                try:
                    tracer.end_trace(trace, output="error")
                except Exception:
                    pass
            raise

    # ── Analyze (visual QA) ───────────────────────────────────────────
    async def analyze(
        self,
        image: LoadedImage,
        question: str,
        *,
        enable_trace: bool = True,
    ) -> AnalyzeResponse:
        tracer = get_tracer() if enable_trace else None
        trace = None
        if tracer:
            try:
                trace = tracer.start_trace(
                    name="vision_analyze",
                    input={
                        "question": _truncate(question),
                        "image_size": {"width": image.width, "height": image.height},
                    },
                )
            except Exception:
                logger.exception("Failed to start Langfuse trace (analyze)")
                trace = None

        try:
            provider = default_analyze_provider()
            answer = await provider.analyze(image, question)

            logger.info(f"Image analyzed via '{provider.name}'")
            result = AnalyzeResponse(
                answer=answer,
                provider=provider.name,
                model=settings.openai_vision_model,
            )

            if tracer and trace:
                try:
                    if provider.name == "openai":
                        tracer.trace_llm_call(
                            trace=trace,
                            name="vision_analyze_llm",
                            model=settings.openai_vision_model,
                            input_messages=[
                                {"role": "user", "content": _truncate(question)}
                            ],
                            output=_truncate(answer),
                        )
                    tracer.end_trace(trace, output=_truncate(answer))
                except Exception:
                    logger.exception("Failed to end Langfuse trace (analyze)")

            return result
        except Exception:
            if tracer and trace:
                try:
                    tracer.end_trace(trace, output="error")
                except Exception:
                    pass
            raise

    # ── Detect (locate anything) ──────────────────────────────────────
    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float | None = None,
        *,
        enable_trace: bool = True,
        session_id: str | None = None,
    ) -> DetectResponse:
        tracer = get_tracer() if enable_trace else None
        trace = None
        effective_threshold = (
            threshold if threshold is not None else settings.detection_threshold
        )

        if tracer:
            try:
                trace = tracer.start_trace(
                    name="vision_detect",
                    input={
                        "labels": labels,
                        "threshold": effective_threshold,
                        "image_size": {"width": image.width, "height": image.height},
                    },
                    session_id=session_id,
                )
            except Exception:
                logger.exception("Failed to start Langfuse trace (detect)")
                trace = None

        try:
            provider = default_detector_provider()
            detections = await provider.detect(image, labels, effective_threshold)

            logger.info(
                f"Detected {len(detections)} object(s) via '{provider.name}' "
                f"for labels={labels}"
            )
            result = DetectResponse(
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

            if tracer and trace:
                try:
                    summary = {
                        "count": result.count,
                        "provider": result.provider,
                        "labels_found": [d.label for d in result.detections],
                    }
                    span = tracer.start_span(
                        trace,
                        "detect_provider",
                        input={"provider": provider.name, "labels": labels},
                    )
                    tracer.end_span(span, output=summary)
                    if provider.name == "openai":
                        tracer.trace_llm_call(
                            trace=trace,
                            name="vision_detect_llm",
                            model=settings.openai_vision_model,
                            input_messages=[
                                {"role": "user", "content": f"labels={labels}"}
                            ],
                            output=str(summary),
                        )
                    tracer.end_trace(trace, output=str(summary))
                except Exception:
                    logger.exception("Failed to end Langfuse trace (detect)")

            return result
        except Exception:
            if tracer and trace:
                try:
                    tracer.end_trace(trace, output="error")
                except Exception:
                    pass
            raise
