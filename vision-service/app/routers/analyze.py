from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.dependencies import ApiKey, VisionServiceDep
from app.preprocessing.image import load_from_base64, load_from_bytes
from app.schemas.analyze import AnalyzeRequest, AnalyzeResponse

router = APIRouter(prefix="/api/vision", tags=["Vision"])


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Answer a question about an image (multipart file upload)",
)
async def analyze_upload(
    _: ApiKey,
    service: VisionServiceDep,
    file: Annotated[UploadFile, File(description="Image file to analyze")],
    question: Annotated[str, Form(description="Question about the image")],
) -> AnalyzeResponse:
    """
    Visual QA — "is picture mein kya ho raha ho sakta hai?" jaisa sawaal
    image ke saath multipart upload karo.
    """
    raw = await file.read()
    image = load_from_bytes(raw, declared_mime=file.content_type)
    return await service.analyze(image, question)


@router.post(
    "/analyze/json",
    response_model=AnalyzeResponse,
    summary="Answer a question about an image (base64 JSON body)",
)
async def analyze_json(
    _: ApiKey,
    service: VisionServiceDep,
    data: AnalyzeRequest,
) -> AnalyzeResponse:
    """API-to-API path — image base64 + question JSON body mein."""
    image = load_from_base64(data.image)
    return await service.analyze(image, data.question)
