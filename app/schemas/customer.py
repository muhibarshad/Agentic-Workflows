from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import SanitizedModel


class SegmentCreate(SanitizedModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    geography: str | None = None
    language: str | None = None
    age_range: str | None = None
    persona: str | None = None
    pain_points: list[str] = Field(default_factory=list)
    preferred_channels: list[str] = Field(default_factory=list)
    size_estimate: int | None = Field(None, ge=0)


class SegmentUpdate(SanitizedModel):
    name: str | None = None
    description: str | None = None
    geography: str | None = None
    language: str | None = None
    age_range: str | None = None
    persona: str | None = None
    pain_points: list[str] | None = None
    preferred_channels: list[str] | None = None
    size_estimate: int | None = Field(None, ge=0)


class SegmentResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    geography: str | None
    language: str | None
    age_range: str | None
    persona: str | None
    pain_points: list[str]
    preferred_channels: list[str]
    size_estimate: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CustomerCreate(SanitizedModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=32)
    city: str | None = None
    segment_id: UUID | None = None
    lifetime_value: Decimal = Field(default=Decimal("0"), ge=0)
    total_orders: int = Field(default=0, ge=0)
    preferences: dict = Field(default_factory=dict)


class CustomerUpdate(SanitizedModel):
    full_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    city: str | None = None
    segment_id: UUID | None = None
    lifetime_value: Decimal | None = Field(None, ge=0)
    total_orders: int | None = Field(None, ge=0)
    preferences: dict | None = None


class CustomerResponse(BaseModel):
    id: UUID
    full_name: str
    email: str | None
    phone: str | None
    city: str | None
    segment_id: UUID | None
    lifetime_value: Decimal
    total_orders: int
    preferences: dict
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SegmentationSummary(BaseModel):
    segment_id: UUID | None
    segment_name: str
    customers: int
    total_lifetime_value: Decimal
    avg_orders: float
