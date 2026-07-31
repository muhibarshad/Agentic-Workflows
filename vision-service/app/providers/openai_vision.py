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
    "You are a precise vision assistant describing ONE attached photograph.\n"
    "Rules:\n"
    "- Describe ONLY what is visible in the attached image.\n"
    "- Cover: main subjects/people, setting/background, notable objects, "
    "visible text/logos, and any activity.\n"
    "- Be factual and concise. Do not invent details you cannot see.\n"
    "- Do not give general encyclopedic knowledge unrelated to this photo.\n"
    "- If the user adds a focus hint, still ground every claim in the image."
)
_ANALYZE_SYSTEM = (
    "You are a careful visual question-answering assistant. The user will "
    "attach ONE photo and ask a question about THAT photo.\n"
    "Rules:\n"
    "- Answer ONLY from what is visible in the attached image.\n"
    "- Never answer as general world knowledge, trivia, shopping advice, "
    "or 'such paintings exist in galleries/museums'.\n"
    "- If the question has typos, interpret the intended meaning about the image.\n"
    "- If something is present, say yes and describe WHERE it appears in the "
    "frame (e.g. top-left, above the person's head, on the wall).\n"
    "- If it is not visible, say clearly that it is not in the image.\n"
    "- Be specific and concise."
)
_DETECT_SYSTEM = (
    "You are an object-detection engine for ONE attached photograph.\n"
    "Rules:\n"
    "- Find every instance of the requested labels that is VISIBLE in the image.\n"
    "- Labels may be short names ('flag') or longer phrases ('tree painting'); "
    "match the intended object, including minor typos.\n"
    "- Return absolute pixel boxes [x1, y1, x2, y2] with origin at the "
    "image top-left. Boxes must stay inside the image bounds.\n"
    "- Use tight boxes around each object. One box per distinct instance.\n"
    "- confidence is your estimate in [0, 1].\n"
    "- Do NOT invent objects that are not visible. If none match, return "
    "an empty detections list.\n"
    "- Return strictly valid JSON matching the provided schema. "
    "No prose outside JSON."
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
        focus = (prompt or "").strip()
        if focus:
            user_text = (
                "Describe what is shown in the attached image. "
                f"Extra focus (still stay grounded in the image): {focus}"
            )
        else:
            user_text = (
                "Describe what is shown in the attached image: people, "
                "objects, setting, visible text, and activity."
            )
        return await self._chat(
            _DESCRIBE_SYSTEM, user_text, image, temperature=0.1
        )

    # ── VLM: analyze ──────────────────────────────────────────────────
    async def analyze(self, image: LoadedImage, question: str) -> str:
        # Question ko explicitly image pe ground karo — raw question aksar
        # model ko general-knowledge mode mein le jati hai (especially typos
        # wale prompts pe), isliye framing zaroori hai.
        user_text = (
            "Look carefully at the attached image. Answer this question "
            f"about what is shown in the image only:\n\n{question.strip()}"
        )
        return await self._chat(
            _ANALYZE_SYSTEM, user_text, image, temperature=0.0
        )

    # ── Detector: detect ──────────────────────────────────────────────
    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float,
    ) -> list[Detection]:
        cleaned = [label.strip() for label in labels if label and label.strip()]
        labels_blob = "\n".join(f"- {label}" for label in cleaned)
        user_text = (
            f"Image size: {image.width}x{image.height} pixels "
            "(origin = top-left).\n"
            "Locate every visible instance of these labels in the attached "
            f"image:\n{labels_blob}\n"
            "Return JSON detections only for what you can actually see."
        )
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": _DETECT_SYSTEM},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": image.to_data_url(),
                                    "detail": "high",
                                },
                            },
                            {"type": "text", "text": user_text},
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
    async def _chat(
        self,
        system: str,
        user_text: str,
        image: LoadedImage,
        temperature: float = 0.2,
    ) -> str:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {
                        "role": "user",
                        "content": [
                            # Image pehle — model ko pehle visual context mile.
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": image.to_data_url(),
                                    "detail": "high",
                                },
                            },
                            {"type": "text", "text": user_text},
                        ],
                    },
                ],
                temperature=temperature,
            )
        except OpenAIError as exc:
            logger.error(f"OpenAI vision call failed: {exc}")
            raise ExternalServiceError(f"OpenAI vision error: {exc}") from exc

        return (response.choices[0].message.content or "").strip()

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
        for item in data.get("detections", []):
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
