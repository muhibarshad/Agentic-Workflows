from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.dependencies import ApiKey, VisionServiceDep
from app.preprocessing.image import load_from_base64, load_from_bytes
from app.schemas.describe import DescribeRequest, DescribeResponse

router = APIRouter(prefix="/api/vision", tags=["Vision"])


@router.post(
    "/describe",
    response_model=DescribeResponse,
    summary="Describe an image (multipart file upload)",
)
async def describe_upload(
    _: ApiKey,
    service: VisionServiceDep,
    file: Annotated[UploadFile, File(description="Image file to describe")],
    prompt: Annotated[str | None, Form()] = None,
) -> DescribeResponse:
    """
    Swagger-friendly path — image ko multipart file ke taur pe upload karo.
    Frontend/browser uploads aur `/docs` se manual testing ke liye best.
    """
    raw = await file.read()
    image = load_from_bytes(raw, declared_mime=file.content_type)
    return await service.describe(image, prompt)


@router.post(
    "/describe/json",
    response_model=DescribeResponse,
    summary="Describe an image (base64 JSON body)",
)
async def describe_json(
    _: ApiKey,
    service: VisionServiceDep,
    data: DescribeRequest,
) -> DescribeResponse:
    """
    API-to-API path — image base64 JSON body mein. Main RAG app isay
    programmatically call karega (image → text for ingestion).
    """
    image = load_from_base64(data.image)
    return await service.describe(image, data.prompt)
