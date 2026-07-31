from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.dependencies import ApiKey, VisionServiceDep
from app.preprocessing.image import load_from_base64, load_from_bytes
from app.schemas.detect import DetectRequest, DetectResponse

router = APIRouter(prefix="/api/vision", tags=["Vision"])


@router.post(
    "/detect",
    response_model=DetectResponse,
    summary="Locate objects in an image (multipart file upload)",
)
async def detect_upload(
    _: ApiKey,
    service: VisionServiceDep,
    file: Annotated[UploadFile, File(description="Image file to run detection on")],
    labels: Annotated[
        list[str],
        Form(description="Labels to locate (repeat the field for multiple)."),
    ],
    threshold: Annotated[float | None, Form(ge=0.0, le=1.0)] = None,
) -> DetectResponse:
    """
    Open-vocabulary detection ("locate anything") — image upload karo aur
    `labels` field repeat karke jitne chaho objects locate karwao.
    Provider `VISION_DETECT_PROVIDER` se decide hota hai (openai | local).
    """
    raw = await file.read()
    image = load_from_bytes(raw, declared_mime=file.content_type)
    return await service.detect(image, labels, threshold)


@router.post(
    "/detect/json",
    response_model=DetectResponse,
    summary="Locate objects in an image (base64 JSON body)",
)
async def detect_json(
    _: ApiKey,
    service: VisionServiceDep,
    data: DetectRequest,
) -> DetectResponse:
    """API-to-API path — image base64 + labels list JSON body mein."""
    image = load_from_base64(data.image)
    return await service.detect(image, data.labels, data.threshold)
