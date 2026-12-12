"""
BusinessProfile — the business's identity within a workspace.

Phase 1 only needs enough fields to answer "whose business is this, and
what basic context does every agent need" (industry, model, locale). The
full structured "Business Operating Blueprint" (products, policies, brand
voice, etc.) is built by Phase 2's onboarding engine — deliberately not
growing this model ahead of that phase (scope creep is called out as a
real risk in Section 10 of the blueprint).

STATUS: Phase 1 identity + Phase 2 onboarding fields (policies, goals,
integrations, generated blueprint).
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models._base import JSONType

if TYPE_CHECKING:
    from app.models.workspace import Workspace


class BusinessIndustry(str, enum.Enum):
    ECOMMERCE = "ecommerce"
    RETAIL = "retail"
    SERVICES = "services"
    FOOD_AND_BEVERAGE = "food_and_beverage"
    HEALTHCARE = "healthcare"
    MANUFACTURING = "manufacturing"
    OTHER = "other"


class BusinessModel(str, enum.Enum):
    D2C = "d2c"
    B2B = "b2b"
    WHOLESALE = "wholesale"
    SERVICE = "service"
    HYBRID = "hybrid"


class BusinessProfile(Base):
    """One business profile per workspace (enforced by the unique FK below)."""

    __tablename__ = "business_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,  # <- this is what makes it a 1:1 with Workspace
        index=True,
    )

    business_name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(
        String(30), nullable=False, default=BusinessIndustry.OTHER.value
    )
    business_model: Mapped[str] = mapped_column(
        String(20), nullable=False, default=BusinessModel.D2C.value
    )

    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")

    # --- Phase 2: onboarding wizard data ---
    website: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Step 3 — target market summary (segments live in customer_segments).
    target_market: Mapped[dict] = mapped_column(
        JSONType, nullable=False, default=dict
    )
    # Step 4 — refund policy, discount limits, tone, approval thresholds.
    policies: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    # Step 5 — email / CRM / e-commerce connectors (placeholders for now).
    integrations: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    # Step 6 — revenue/lead targets, budget, timeline, success criteria.
    goals: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    # Generated Business Operating Blueprint (source of truth for agents).
    blueprint: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    onboarding_step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    workspace: Mapped["Workspace"] = relationship(back_populates="business_profile")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<BusinessProfile id={self.id} name={self.business_name!r}>"