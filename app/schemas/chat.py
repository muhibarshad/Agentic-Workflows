from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict

# =====================================================
# Request Schema
# =====================================================


class ChatQueryRequest(BaseModel):
    """
    User jab website ke data ke against sawaal poochta hai.
    """

    website_id: UUID
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(
        default=None,
        description=(
            "Optional conversation/session ID. "
            "Pass same ID for all messages in same chat thread to "
            "group them in Langfuse Sessions dashboard."
        ),
    )


# =====================================================
# Response Schemas
# =====================================================


class ChatResponse(BaseModel):
    """
    RAG pipeline chalne ke baad final response —
    question, answer, transparency ke liye retrieved context,
    aur session_id (taake frontend agle request mein reuse kare).
    """

    id: UUID
    website_id: UUID
    question: str
    answer: str
    retrieved_context: str | None = None
    created_at: datetime
    session_id: str | None = Field(
        default=None,
        description=(
            "Session ID for Langfuse conversation grouping. "
            "Frontend ko isko agle request mein ChatQueryRequest.session_id "
            "ke taur pe wapas bhejna hai taake poori conversation ek "
            "hi session mein group ho."
        ),
    )

    model_config = ConfigDict(from_attributes=True)


class ChatHistoryResponse(BaseModel):
    """
    Kisi website ke saath ka poora chat history (conversation list).
    """

    items: list[ChatResponse]
    count: int
