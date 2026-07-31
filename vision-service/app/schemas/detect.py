from pydantic import BaseModel, Field

# =====================================================
# Request Schema (JSON / base64 path)
# =====================================================


class DetectRequest(BaseModel):
    """
    Open-vocabulary object detection request — "locate anything".
    `labels` koi bhi free-text categories ho sakti hain (fixed class list
    nahi), e.g. ["person", "red car", "fire extinguisher"].
    """

    image: str = Field(
        ...,
        description=(
            "Base64-encoded image. Plain base64 ya `data:image/...;base64,...` "
            "data-URL dono chalte hain."
        ),
    )
    labels: list[str] = Field(
        ...,
        min_length=1,
        description="Locate karne ke liye labels (open-vocabulary).",
    )
    threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Confidence cutoff (0-1). None → server default. "
            "NOTE: local NVIDIA detector confidence nahi deta, isliye uske "
            "liye yeh ignore hota hai (response.provider dekho)."
        ),
    )


# =====================================================
# Response Schemas
# =====================================================


class DetectionOut(BaseModel):
    """Ek detected object — label, confidence, aur pixel-space box."""

    label: str
    confidence: float
    box: list[float] = Field(
        ...,
        description="[x1, y1, x2, y2] absolute pixel coords (top-left origin).",
    )


class ImageSize(BaseModel):
    width: int
    height: int


class DetectResponse(BaseModel):
    """Detection result set + metadata."""

    detections: list[DetectionOut]
    count: int
    provider: str
    image_size: ImageSize
