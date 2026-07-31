from pydantic import BaseModel, Field

# =====================================================
# Request Schema (JSON / base64 path)
# =====================================================


class AnalyzeRequest(BaseModel):
    """
    Image ke baare mein ek specific sawaal poochne ke liye (visual QA).
    Example: "is picture mein kya ho raha ho sakta hai?" — CCTV/camera
    frame ka analysis, ya kisi bhi image ke bare mein question.
    """

    image: str = Field(
        ...,
        description=(
            "Base64-encoded image. Plain base64 ya `data:image/...;base64,...` "
            "data-URL dono chalte hain."
        ),
    )
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Image ke baare mein sawaal.",
    )


# =====================================================
# Response Schema
# =====================================================


class AnalyzeResponse(BaseModel):
    """Visual-QA answer + provider/model metadata."""

    answer: str
    provider: str
    model: str
