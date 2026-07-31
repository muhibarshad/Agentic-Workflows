from __future__ import annotations

import json

from openai import AsyncOpenAI, OpenAIError

from app.config import settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.preprocessing.image import LoadedImage
from app.providers.base import (
    Detection,
    ObjectDetectorProvider,
    VisionLanguageProvider,
)

logger = get_logger(__name__)

# ── Singleton client ────────────────────────────────────────────────────
# Main app ke embedder.py / llm_client.py jaisa pattern — AsyncOpenAI client
# ek hi baar banao aur reuse karo (har request pe naya banana wasteful +
# connection pool waste karta hai).
_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _client


# ── Default prompts ─────────────────────────────────────────────────────
_DESCRIBE_SYSTEM = (
    "You are a precise vision assistant. Describe the given image factually "
    "and concisely: the main subjects, setting, notable objects, text, and "
    "any activity taking place. Avoid speculation beyond what is visible."
)
_ANALYZE_SYSTEM = (
    "You are a careful vision analyst. Answer the user's question about the "
    "image using only what is visually evident. If the image does not contain "
    "enough information to answer, say so plainly."
)
_DETECT_SYSTEM = (
    "You are an object detection engine. Given an image and a list of target "
    "labels, return every matching instance you can see as a bounding box in "
    "absolute pixel coordinates [x1, y1, x2, y2] with the top-left of the "
    "image as the origin. Only include the requested labels. Return strictly "
    "valid JSON matching the provided schema."
)

# JSON schema for structured detection output (OpenAI json_schema mode).
_DETECTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "detections": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "label": {"type": "string"},
                    "confidence": {"type": "number"},
                    "box": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                },
                "required": ["label", "confidence", "box"],
            },
        }
    },
    "required": ["detections"],
}


class OpenAIVisionProvider(VisionLanguageProvider, ObjectDetectorProvider):
    """
    OpenAI-backed implementation of BOTH the VLM (describe/analyze) and the
    detector (detect) contracts.

    Image inline `data:` URL ke through bheji jati hai (LoadedImage.to_data_url)
    — koi public URL/hosting ki zaroorat nahi. Saari SDK errors ko
    ExternalServiceError mein wrap karte hain (main app ke providers.py jaisa),
    taake middleware ek clean 502 return kare.
    """

    name = "openai"

    def __init__(self) -> None:
        self.client = _get_client()
        self.model = settings.openai_vision_model

    # ── VLM: describe ─────────────────────────────────────────────────
    async def describe(self, image: LoadedImage, prompt: str | None = None) -> str:
        user_text = prompt or "Describe this image."
        return await self._chat(_DESCRIBE_SYSTEM, user_text, image)

    # ── VLM: analyze ──────────────────────────────────────────────────
    async def analyze(self, image: LoadedImage, question: str) -> str:
        return await self._chat(_ANALYZE_SYSTEM, question, image)

    # ── Detector: detect ──────────────────────────────────────────────
    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float,
    ) -> list[Detection]:
        user_text = (
            f"Image size is {image.width}x{image.height} pixels. "
            f"Detect the following labels: {', '.join(labels)}."
        )
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": _DETECT_SYSTEM},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_text},
                            {
                                "type": "image_url",
                                "image_url": {"url": image.to_data_url()},
                            },
                        ],
                    },
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "detections",
                        "schema": _DETECTION_SCHEMA,
                        "strict": True,
                    },
                },
                temperature=0,
            )
        except OpenAIError as exc:
            logger.error(f"OpenAI detect failed: {exc}")
            raise ExternalServiceError(f"OpenAI vision error: {exc}") from exc

        raw = response.choices[0].message.content or "{}"
        return self._parse_detections(raw, threshold)

    # ── Shared chat helper (describe/analyze) ─────────────────────────
    async def _chat(self, system: str, user_text: str, image: LoadedImage) -> str:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_text},
                            {
                                "type": "image_url",
                                "image_url": {"url": image.to_data_url()},
                            },
                        ],
                    },
                ],
                temperature=0.2,
            )
        except OpenAIError as exc:
            logger.error(f"OpenAI vision call failed: {exc}")
            raise ExternalServiceError(f"OpenAI vision error: {exc}") from exc

        return (response.choices[0].message.concontenttent or "").strip()

    @staticmethod
    def _parse_detections(raw: str, threshold: float) -> list[Detection]:
        """
        json_schema strict mode ke bawajood defensive parse karte hain —
        malformed output kabhi bhi poori request ko crash na kare.
        """
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("OpenAI detect returned non-JSON output — treating as empty")
            return []

        detections: list[Detection] = []
        for item in dataDetection.get("detections", []):
            box = item.get("box") or []
            confidence = float(item.get("confidence", 0.0))
            if len(box) != 4 or confidence < threshold:
                continue
            detections.append(
                Detection(
                    label=str(item.get("label", "")),
                    confidence=confidence,
                    box=[float(v) for v in box],
                )
            )
        return detections
