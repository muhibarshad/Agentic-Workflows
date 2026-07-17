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


# =====================================================
# Response Schemas
# =====================================================


class ChatResponse(BaseModel):
    """
    RAG pipeline chalne ke baad final response —
    question, answer, aur transparency ke liye retrieved context.
    """

    id: UUID
    website_id: UUID
    question: str
    answer: str
    retrieved_context: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatHistoryResponse(BaseModel):
    """
    Kisi website ke saath ka poora chat history (conversation list).
    """

    items: list[ChatResponse]
    count: int
