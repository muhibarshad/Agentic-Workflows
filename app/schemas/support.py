from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import SanitizedModel


class TicketCreate(SanitizedModel):
    customer_name: str = Field(..., min_length=1, max_length=255)
    customer_email: EmailStr | None = None
    channel: str = Field(default="email", max_length=30)
    subject: str = Field(..., min_length=1, max_length=255)
    message: str = Field(..., min_length=1, max_length=10_000)
    auto_process: bool = True


class TicketReply(SanitizedModel):
    reply: str = Field(..., min_length=1, max_length=10_000)
    send: bool = True


class TicketResponse(BaseModel):
    id: UUID
    customer_name: str
    customer_email: str | None
    channel: str
    subject: str
    message: str
    intent: str | None
    intent_confidence: float | None
    urgency: str | None
    risk_level: str | None
    status: str
    draft_reply: str | None
    final_reply: str | None
    knowledge_refs: list
    resolution_route: str | None
    injection_flagged: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TicketClassification(BaseModel):
    intent: str
    intent_confidence: float
    urgency: str
    risk_level: str
    route: str
    draft_reply: str
    knowledge_refs: list
    injection_flagged: bool
