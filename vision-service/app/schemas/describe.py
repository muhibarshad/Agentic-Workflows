from pydantic import BaseModel, Field

# =====================================================
# Request Schema (JSON / base64 path)
# =====================================================


class DescribeRequest(BaseModel):
    """
    Base64 image ka natural-language description maangne ke liye request.

    Yeh wahi endpoint hai jo aage chal ke main RAG app consume karega —
    image ka text description le ke usay documents ke saath ingest karne
    ke liye (image → searchable text).
    """

    image: str = Field(
        ...,
        description=(
            "Base64-encoded image. Plain base64 ya `data:image/...;base64,...` "
            "data-URL dono chalte hain."
        ),
    )
    prompt: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional steering, e.g. 'focus on safety hazards'.",
    )


# =====================================================
# Response Schema
# =====================================================


class DescribeResponse(BaseModel):
    """Image description ka result + kaunsa provider/model use hua."""

    description: str
    provider: str
    model: str
