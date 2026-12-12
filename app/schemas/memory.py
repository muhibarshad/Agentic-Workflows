from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.memory import MemoryCategory
from app.schemas.common import SanitizedModel


class MemoryWrite(SanitizedModel):
    category: MemoryCategory
    key: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1, max_length=10_000)
    scope_key: str | None = None
    business_approved: bool = True
    allow_sensitive: bool = False
    confidence: float = Field(1.0, ge=0, le=1)


class MemoryResponse(BaseModel):
    id: UUID
    category: str
    scope_key: str | None
    key: str
    content: str
    importance: float
    confidence: float
    is_sensitive: bool
    is_encrypted: bool
    is_immutable: bool
    status: str
    source_type: str
    source_id: str | None
    created_by: str
    expires_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MemoryWriteResult(BaseModel):
    stored: bool
    decision: str
    reason: str
    memory: MemoryResponse | None = None


class MemoryReview(BaseModel):
    approve: bool
