from __future__ import annotations

import asyncio
import re
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.preprocessing.image import LoadedImage
from app.providers.base import Detection, ObjectDetectorProvider

logger = get_logger(__name__)


# NVIDIA LocateAnything ka raw output `<ref>label</ref><box><x1><y1><x2><y2></box>`
# format mein hota hai; coordinates normalized integers [0, 1000] range mein.
# Yeh regex label + box dono ek saath capture karta hai.
_REF_BOX_PATTERN = re.compile(
    r"<ref>(.*?)</ref>\s*<box><(\d+)><(\d+)><(\d+)><(\d+)></box>"
)
# Fallback — boxes jinke saath <ref> label na ho.
_BOX_ONLY_PATTERN = re.compile(r"<box><(\d+)><(\d+)><(\d+)><(\d+)></box>")


@lru_cache(maxsize=1)
def _get_client() -> Any:
    """
    gradio_client.Client ka singleton — Space se connect karke uska API
    schema fetch karta hai (network call), isliye ise reuse karna zaroori
    hai. Agar gradio_client install nahi (core dep hai, hona chahiye) ya
    Space reachable na ho to ExternalServiceError.
    """
    try:
        from gradio_client import Client
    except ImportError as exc:  # pragma: no cover - core dep, defensive
        raise ExternalServiceError(
            "gradio_client not installed — cannot use hf_space detect provider"
        ) from exc

    try:
        logger.info(f"Connecting to HF Space '{settings.hf_space_id}'...")
        return Client(settings.hf_space_id, hf_token=settings.hf_token)
    except Exception as exc:
        raise ExternalServiceError(
            f"Could not connect to HF Space '{settings.hf_space_id}': {exc}"
        ) from exc


class HFSpaceDetectorProvider(ObjectDetectorProvider):
    """
    NVIDIA LocateAnything ko uske official Hugging Face Space (NVIDIA A100 /
    ZeroGPU) ke through call karta hai — humari machine par koi GPU ya heavy
    ML deps nahi chahiye, sirf `gradio_client`.

    Yeh bhi ObjectDetectorProvider contract implement karta hai, isliye
    service/router layer ko farq nahi parta ke detect openai se hua, local
    GPU se, ya HF Space se — teenon same Detection list dete hain.

    Space endpoint (verified): api_name="/run_inference". Yeh detections list
    aur raw "<ref>label</ref><box>..</box>" text dono deta hai — hum raw text
    parse karte hain kyunki uska coordinate space ([0,1000] normalized)
    documented + deterministic hai.

    NOTE (threshold): LocateAnything confidence scores nahi deti, isliye
    threshold yahan no-op hai aur har detection confidence=1.0 hai (openai
    provider threshold honor karta hai — yeh trade-off /health + response
    metadata mein transparent hai).
    """

    name = "hf_space"

    async def detect(
        self,
        image: LoadedImage,
        labels: list[str],
        threshold: float,
    ) -> list[Detection]:
        if not labels:
            return []

        loop = asyncio.get_running_loop()
        # gradio_client.predict() blocking network call hai (upload + queue +
        # inference) — event loop block na ho isliye thread pool mein bhejte
        # hain (async_rerank_chunks / local provider jaisa pattern).
        raw_text = await loop.run_in_executor(
            None, self._call_space, image.raw_bytes, image.mime_type, labels
        )
        return _parse_ref_boxes(raw_text, labels, image.width, image.height)

    def _call_space(self, raw_bytes: bytes, mime_type: str, labels: list[str]) -> str:
        """
        BLOCKING — image ko temp file mein likho (gradio_client file path
        maangta hai), Space ka /run_inference call karo, aur raw model text
        wapas lo.
        """
        from gradio_client import handle_file

        client = _get_client()
        suffix = _suffix_for_mime(mime_type)

        # NamedTemporaryFile — gradio_client path leta hai; call ke baad delete.
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                suffix=suffix, delete=False
            ) as tmp:
                tmp.write(raw_bytes)
                tmp_path = tmp.name

            result = client.predict(
                # ── args order verified from Space app.py ──
                "Image",                       # 1  input_type
                handle_file(tmp_path),         # 2  image_file
                None,                          # 3  video_file
                "Detection",                   # 4  task_type
                ", ".join(labels),             # 5  category (comma-separated)
                settings.hf_space_model_mode,  # 6  model_mode
                0.7,                           # 7  temp
                0.9,                           # 8  top_p
                20,                            # 9  top_k
                None,                          # 10 short_size
                None,                          # 11 question_override
                4,                             # 12 max_video_frames
                Noneapi_name=settings.hf_space_api_name,
            )
        except Exception as exc:
            logger.error(f"HF Space detect failed: {exc}")
            raise ExternalServiceError(f"HF Space inference error: {exc}") from exc
        finally:
            if tmp_path:
                Path(tmp_path).unlink(missing_ok=True)

        return _extract_raw_text(result)


# =====================================================
# Response helpers (pure functions — unit-testable, no network)
# =====================================================
def _extract_raw_text(result: Any) -> str:
    """
    Space `(image, video, meta)` tuple return karta hai. `meta` dict mein
    `raw_text` field hai jismein `<ref>/<box>` tokens hote hain. Defensive:
    result ki shape thodi bhi different ho to gracefully "" return karo.
    """
    meta: Any = None
    if isinstance(result, (list, tuple)) and len(result) >= 3:
        meta = result[2]
    elif isinstance(result, dict):
        meta = result

    if not isinstance(meta, dict):
        return ""

    if meta.get("success") is False:
        raise ExternalServiceError(
            f"HF Space returned error: {meta.get('error', 'unknown')}"
        )

    return str(meta.get("raw_text", "") or "")


def _parse_ref_boxes(
    raw_text: str,
    labels: list[str],
    image_width: int,
    image_height: int,
) -> list[Detection]:
    """
    Raw model text se `<ref>label</ref><box>..</box>` pairs nikaal ke
    pixel-space Detection banata hai. Coordinates [0,1000] normalized hoti
    hain, isliye image size se scale karte hain (model card ka formula).
    """
    detections: list[Detection] = []

    for match in _REF_BOX_PATTERN.finditer(raw_text):
        label = match.group(1).strip() or _fallback_label(labels)
        x1, y1, x2, y2 = (int(g) for g in match.groups()[1:])
        detections.append(_make_detection(label, x1, y1, x2, y2, image_width, image_height))

    # Agar koi <ref>-tagged box na mila lekin plain boxes hain, unhe bhi lo.
    if not detections:
        fallback = _fallback_label(labels)
        for match in _BOX_ONLY_PATTERN.finditer(raw_text):
            x1, y1, x2, y2 = (int(g) for g in match.groups())
            detections.append(
                _make_detection(fallback, x1, y1, x2, y2, image_width, image_height)
            )

    return detections


def _make_detection(
    label: str, x1: int, y1: int, x2: int, y2: int, w: int, h: int
) -> Detection:
    return Detection(
        label=label,
        confidence=1.0,  # LocateAnything scores nahi deti
        box=[x1 / 1000 * w, y1 / 1000 * h, x2 / 1000 * w, y2 / 1000 * h],
    )


def _fallback_label(labels: list[str]) -> str:
    return labels[0].strip() if len(labels) == 1 else ", ".join(l.strip() for l in labels)


def _suffix_for_mime(mime_type: str) -> str:
    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }.get(mime_type, ".png")
