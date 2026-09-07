"""
BusinessProfile — the business's identity within a workspace.

Phase 1 only needs enough fields to answer "whose business is this, and
what basic context does every agent need" (industry, model, locale). The
full structured "Business Operating Blueprint" (products, policies, brand
voice, etc.) is built by Phase 2's onboarding engine — deliberately not
growing this model ahead of that phase (scope creep is called out as a
real risk in Section 10 of the blueprint).

STATUS: CREATE (new file, Phase 1). Not yet wired to a router endpoint —
that's Phase 2's job. This phase just lays the data + repository layer so
Phase 2 doesn't need another migration.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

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