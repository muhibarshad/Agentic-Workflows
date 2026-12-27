from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import SanitizedModel


class CampaignCreate(SanitizedModel):
    name: str = Field(..., min_length=2, max_length=255)
    objective: str | None = None
    channels: list[str] = Field(default_factory=list)
    product_ids: list[UUID] = Field(default_factory=list)
    target_segment: str | None = None
    target_location: str | None = None
    budget: Decimal = Field(default=Decimal("0"), ge=0)
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    content: dict = Field(default_factory=dict)


class CampaignGenerateRequest(SanitizedModel):
    """Ask the Marketing agent to draft a campaign (no side effects beyond a draft)."""

    product_ids: list[UUID] = Field(default_factory=list)
    location: str | None = None
    target_segment: str | None = None
    channels: list[str] = Field(default_factory=list)
    budget: float = Field(default=0, ge=0)
    discount_percent: float | None = Field(None, ge=0, le=100)
    duration_days: int = Field(default=14, ge=1, le=365)


class CampaignUpdate(SanitizedModel):
    name: str | None = None
    objective: str | None = None
    channels: list[str] | None = None
    target_segment: str | None = None
    budget: Decimal | None = Field(None, ge=0)
    discount_percent: Decimal | None = Field(None, ge=0, le=100)
    content: dict | None = None
    metrics: dict | None = None


class CampaignResponse(BaseModel):
    id: UUID
    name: str
    objective: str | None
    channels: list[str]
    target_segment: str | None
    target_location: str | None
    product_ids: list[str]
    budget: Decimal
    currency: str
    discount_percent: Decimal
    status: str
    content: dict
    metrics: dict
    starts_at: datetime | None
    ends_at: datetime | None
    created_by_agent: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CampaignActionResponse(BaseModel):
    status: str
    campaign: CampaignResponse | None = None
    approval_id: str | None = None
    detail: str | None = None
    quality: dict | None = None
