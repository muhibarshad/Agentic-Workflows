from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.knowledge_source import KnowledgeSourceType
from app.schemas.common import SanitizedModel


class KnowledgeCreate(SanitizedModel):
    title: str = Field(..., min_length=1, max_length=255)
    source_type: KnowledgeSourceType = KnowledgeSourceType.DOCUMENT
    content: str = Field(..., min_length=1, max_length=200_000)
    tags: list[str] = Field(default_factory=list)


class KnowledgeResponse(BaseModel):
    id: UUID
    title: str
    source_type: str
    content: str
    tags: list[str]
    embedding_status: str
    chunk_count: int
    flagged_injection: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class KnowledgeSearchHit(BaseModel):
    source_id: UUID
    title: str
    source_type: str
    content: str
    score: float


class KnowledgeSearchResponse(BaseModel):
    query: str
    hits: list[KnowledgeSearchHit]
