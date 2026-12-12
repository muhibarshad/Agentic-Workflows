"""Input schemas for Business Actions MCP tools."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateCampaignDraftArgs(_Strict):
    name: str = Field(..., min_length=2, max_length=255)
    objective: str | None = Field(None, max_length=2000)
    channels: list[str] = Field(default_factory=list, max_length=10)
    product_ids: list[UUID] = Field(default_factory=list, max_length=50)
    target_segment: str | None = None
    target_location: str | None = None
    budget: Decimal = Field(default=Decimal("0"), ge=0)
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    content: dict = Field(default_factory=dict)
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class PublishCampaignArgs(_Strict):
    campaign_id: UUID
    budget: Decimal = Field(..., ge=0)
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)


class CreateLeadArgs(_Strict):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=32)
    company: str | None = None
    city: str | None = None
    source: str = "agent"
    message: str | None = Field(None, max_length=5000)
    budget: Decimal | None = Field(None, ge=0)
    is_decision_maker: bool | None = None
    need: str | None = None
    timeline_days: int | None = Field(None, ge=0, le=3650)


class UpdateCrmLeadArgs(_Strict):
    lead_id: UUID
    status: str | None = None
    qualification: str | None = None
    score: int | None = Field(None, ge=0, le=100)
    score_breakdown: dict | None = None
    enrichment: dict | None = None
    assigned_to: str | None = None


class DraftReplyArgs(_Strict):
    ticket_id: UUID
    reply: str = Field(..., min_length=1, max_length=10_000)
    knowledge_refs: list[str] = Field(default_factory=list)


class FollowUpArgs(_Strict):
    lead_id: UUID | None = None
    title: str = Field(..., min_length=2, max_length=255)
    channel: str = "email"
    message: str | None = None
    due_in_days: int = Field(1, ge=0, le=365)


class SendEmailArgs(_Strict):
    to: EmailStr
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1, max_length=20_000)
    related_type: str | None = None
    related_id: str | None = None


class SendBulkEmailArgs(_Strict):
    recipients: list[EmailStr] = Field(..., min_length=1, max_length=10_000)
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1, max_length=20_000)
    campaign_id: UUID | None = None


class IssueRefundArgs(_Strict):
    customer_email: EmailStr
    amount: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=2, max_length=1000)
    ticket_id: UUID | None = None


class ChargePaymentArgs(_Strict):
    customer_email: EmailStr
    amount: Decimal = Field(..., gt=0)
    description: str = Field(..., min_length=2, max_length=500)
