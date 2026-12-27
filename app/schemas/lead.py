from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import SanitizedModel


class LeadCreate(SanitizedModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=32)
    company: str | None = Field(None, max_length=255)
    city: str | None = None
    source: str = Field(default="manual", max_length=50)
    message: str | None = Field(None, max_length=5000)
    budget: Decimal | None = Field(None, ge=0)
    is_decision_maker: bool | None = None
    need: str | None = Field(None, max_length=2000)
    timeline_days: int | None = Field(None, ge=0, le=3650)
    auto_process: bool = Field(
        True, description="Run the lead_to_sale workflow immediately"
    )


class LeadUpdate(SanitizedModel):
    status: str | None = None
    assigned_to: str | None = None
    budget: Decimal | None = Field(None, ge=0)
    is_decision_maker: bool | None = None
    need: str | None = None
    timeline_days: int | None = Field(None, ge=0)


class LeadResponse(BaseModel):
    id: UUID
    full_name: str
    email: str | None
    phone: str | None
    company: str | None
    city: str | None
    source: str
    message: str | None
    budget: Decimal | None
    is_decision_maker: bool | None
    need: str | None
    timeline_days: int | None
    status: str
    qualification: str | None
    score: int | None
    score_breakdown: dict
    enrichment: dict
    assigned_to: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeadScorePreview(BaseModel):
    score: int
    qualification: str
    breakdown: dict
    route: str
    escalate: bool
    enrichment: dict


class FollowUpResponse(BaseModel):
    id: UUID
    lead_id: UUID | None
    title: str
    channel: str
    message: str | None
    due_at: datetime
    status: str

    model_config = ConfigDict(from_attributes=True)
