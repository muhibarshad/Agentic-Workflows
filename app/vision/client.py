from __future__ import annotations

import base64

import httpx

from app.config import settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)


class VisionServiceError(ExternalServiceError):
    """Vision-service call fail hone par — AppException hierarchy mein fit."""


class VisionClient:
    """
    Typed async client for the standalone vision-service.

    STATUS: interface stub — abhi RAG pipeline isko call NAHI karta. Yeh
    isliye ready rakha hai taake future mein:
      - ingestion pipeline images ko `describe_image()` se text bana ke
        RAG mein chunk/embed kar sake, aur
      - chat layer images ke bare mein sawaal `analyze()`/`detect()` se
        pooch sake
    bina naye plumbing likhe.

    Design main app ke provider clients (llm_client / embedder) jaisa —
    ek hi jagah HTTP detail, baaki app sirf typed methods dekhta hai.
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = (base_url or settings.vision_service_url).rstrip("/")
        self.api_key = api_key or settings.vision_api_key
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            # Fail loud — misconfiguration ka silent 401 se debug karna mushkil.
            raise VisionServiceError(
                "VISION_API_KEY not configured — cannot call vision-service"
            )
        return {"X-API-Key": self.api_key}

    async def describe_image(
        self, image_bytes: bytes, prompt: str | None = None
    ) -> str:
        """
        Image bytes ko vision-service bhej ke natural-language description
        wapas leta hai. Yeh wahi call hai jo future RAG image-ingestion
        use karega (image → searchable text).
        """
        payload: dict[str, object] = {
            "image": base64.b64encode(image_bytes).decode("ascii")
        }
        if prompt:
            payload["prompt"] = prompt

        data = await self._post_json("/api/vision/describe/json", payload)
        return str(data.get("description", ""))

    async def analyze_image(self, image_bytes: bytes, question: str) -> str:
        """Image ke bare mein ek sawaal ka jawab (visual QA)."""
        payload = {
            "image": base64.b64encode(image_bytes).decode("ascii"),
            "question": question,
        }
        data = await self._post_json("/api/vision/analyze/json", payload)
        return str(data.get("answer", ""))

    async def detect(
        self,
        image_bytes: bytes,
        labels: list[str],
        threshold: float | None = None,
    ) -> list[dict]:
        """Open-vocabulary detection — detections ki list (dicts) return karta hai."""
        payload: dict[str, object] = {
            "image": base64.b64encode(image_bytes).decode("ascii"),
            "labels": labels,
        }
        if threshold is not None:
            payload["threshold"] = threshold

        data = await self._post_json("/api/vision/detect/json", payload)
        return list(data.get("detections", []))

    async def _post_json(self, path: str, payload: dict) -> dict:
        """Shared POST helper — errors ko VisionServiceError mein wrap karta hai."""
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload, headers=self._headers())
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            detail = _safe_error(exc.response)
            logger.error(f"vision-service {path} → {exc.response.status_code}: {detail}")
            raise VisionServiceError(f"vision-service error: {detail}") from exc
        except httpx.HTTPError as exc:
            logger.error(f"vision-service {path} unreachable: {exc}")
            raise VisionServiceError(f"vision-service unreachable: {exc}") from exc


def _safe_error(response: httpx.Response) -> str:
    """vision-service ka {"error": "..."} body nikaalo, warna raw text."""
    try:
        return str(response.json().get("error", response.text))
    except Exception:
        return response.text


# ── Singleton accessor (llm_client / embedder pattern) ────────────────────
_client: VisionClient | None = None


def get_vision_client() -> VisionClient:
    global _client
    if _client is None:
        _client = VisionClient()
    return _client
