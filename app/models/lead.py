"""
Leads (Phase 5/9) + scheduled follow-up tasks.

Score/qualification are written by the Sales agent using BANT
(Budget, Authority, Need, Timeline). ``idempotency_key`` makes CRM
creation retry-safe: the same key in the same workspace never creates a
second lead.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class LeadStatus(str, enum.Enum):
    NEW = "new"
    ENRICHED = "enriched"
    QUALIFIED = "qualified"
    NURTURING = "nurturing"
    CONTACTED = "contacted"
    ESCALATED = "escalated"
    WON = "won"
    LOST = "lost"
    ARCHIVED = "archived"


class LeadQualification(str, enum.Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"
    UNQUALIFIED = "unqualified"


class Lead(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "idempotency_key", name="uq_leads_workspace_idempotency"
        ),
    )

    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # BANT inputs
    budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    is_decision_maker: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    need: Mapped[str | None] = mapped_column(Text, nullable=True)
    timeline_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=LeadStatus.NEW.value, index=True
    )
    qualification: Mapped[str | None] = mapped_column(String(20), nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_breakdown: Mapped[dict] = mapped_column(
        JSONType, nullable=False, default=dict
    )
    enrichment: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    assigned_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)


class FollowUpTask(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "followup_tasks"

    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="email")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
