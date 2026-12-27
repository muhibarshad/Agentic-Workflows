"""
Onboarding wizard (6 steps) + Business Operating Blueprint schemas (Phase 2).
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field, HttpUrl

from app.schemas.common import SanitizedModel
from app.schemas.customer import SegmentCreate
from app.schemas.product import ProductCreate


class IdentityStep(SanitizedModel):
    business_name: str = Field(..., min_length=2, max_length=255)
    industry: str = Field(..., max_length=30)
    business_model: str = Field(default="d2c", max_length=20)
    city: str | None = None
    country: str | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    timezone: str = "UTC"
    website: HttpUrl | None = None
    description: str | None = Field(None, max_length=5000)


class ProductsStep(BaseModel):
    products: list[ProductCreate] = Field(default_factory=list)


class CustomersStep(SanitizedModel):
    target_market: str | None = None
    geography: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    segments: list[SegmentCreate] = Field(default_factory=list)


class PoliciesStep(SanitizedModel):
    refund_policy: str | None = None
    refund_window_days: int | None = Field(None, ge=0, le=365)
    max_discount_percent: float = Field(default=20, ge=0, le=100)
    hard_max_discount_percent: float = Field(default=60, ge=0, le=100)
    campaign_budget_approval_threshold: float = Field(default=50_000, ge=0)
    communication_tone: str = "friendly"
    require_approval_for_crm: bool = False
    require_approval_for_single_email: bool = False
    auto_send_support_replies: bool = True
    forbidden_claims: list[str] | None = None
    shipping_policy: str | None = None


class IntegrationsStep(BaseModel):
    email: dict = Field(
        default_factory=lambda: {"provider": "simulated", "enabled": True}
    )
    crm: dict = Field(
        default_factory=lambda: {"provider": "simulated", "enabled": True}
    )
    ecommerce: dict = Field(
        default_factory=lambda: {"provider": None, "enabled": False}
    )
    messaging: dict = Field(
        default_factory=lambda: {"provider": "simulated", "enabled": False}
    )


class GoalsStep(BaseModel):
    monthly_revenue_target: Decimal | None = Field(None, ge=0)
    monthly_lead_target: int | None = Field(None, ge=0)
    monthly_marketing_budget: Decimal | None = Field(None, ge=0)
    timeline_months: int | None = Field(None, ge=1, le=60)
    success_criteria: list[str] = Field(default_factory=list)
    priorities: list[str] = Field(default_factory=list)


class OnboardingStatus(BaseModel):
    current_step: int
    completed: bool
    steps: dict[str, bool]
    missing_information: list[str]


class Blueprint(BaseModel):
    business_profile: dict
    departments_enabled: list[str]
    products: list[dict]
    customer_segments: list[dict]
    policies: list[dict]
    recommended_agents: list[str]
    recommended_workflows: list[str]
    required_integrations: list[str]
    kpis: list[str]
    missing_information: list[str]
    readiness_score: int
    generated_at: str
