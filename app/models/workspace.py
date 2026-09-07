"""
Workspace model — the tenant boundary for AetherOS.

Every piece of business data (products, customers, campaigns, agent runs,
etc.) added in later phases will be scoped to a workspace_id. This is the
root of multi-tenancy for the whole platform.

STATUS: CREATE (new file, Phase 1).
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.business_profile import BusinessProfile
    from app.models.user import User


class WorkspacePlan(str, enum.Enum):
    """Billing tier (Section 2.4 of the blueprint). Kept as a plain string
    column rather than a native Postgres enum type, so adding a new tier
    later never needs an ALTER TYPE migration."""

    FREE = "free"
    GROWTH = "growth"
    AGENCY = "agency"
    ENTERPRISE = "enterprise"


class Workspace(Base):
    """A tenant / organization. One workspace == one business, for now
    (Phase 1 keeps User <-> Workspace as many-to-one; see
    PHASE1_INTEGRATION_NOTES.md for why, and what changes if you need an
    agency owner managing multiple businesses later).

    This table stays intentionally lean — identity + plan + a free-form
    settings bag. All business-specific fields live on `BusinessProfile`
    so `Workspace` never has to change shape as the business domain grows.
    """

    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    plan: Mapped[str] = mapped_column(
        String(20), nullable=False, default=WorkspacePlan.FREE.value
    )

    # Per-workspace config (feature flags, branding, locale, etc). JSONB
    # keeps this table stable while later phases add settings without a
    # new migration for every small toggle.
    settings: Mapped[dict] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # --- relationships ---
    users: Mapped[list["User"]] = relationship(back_populates="workspace")
    business_profile: Mapped["BusinessProfile | None"] = relationship(
        back_populates="workspace", uselist=False, cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<Workspace id={self.id} slug={self.slug!r} plan={self.plan}>"