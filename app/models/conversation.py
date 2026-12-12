"""
Support tickets (Phase 5/9). The Support agent classifies intent + urgency,
retrieves knowledge, drafts a reply, and routes by risk.
"""

from __future__ import annotations

import enum

from sqlalchemy import Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class TicketIntent(str, enum.Enum):
    FAQ = "faq"
    ORDER_STATUS = "order_status"
    REFUND = "refund"
    COMPLAINT = "complaint"
    TECHNICAL = "technical"
    ESCALATION = "escalation"
    OTHER = "other"


class TicketStatus(str, enum.Enum):
    OPEN = "open"
    DRAFTED = "drafted"
    PENDING_REVIEW = "pending_review"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    CLOSED = "closed"


class SupportTicket(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "support_tickets"

    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="email")
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    intent: Mapped[str | None] = mapped_column(String(30), nullable=True)
    intent_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    urgency: Mapped[str | None] = mapped_column(String(20), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TicketStatus.OPEN.value, index=True
    )
    draft_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    knowledge_refs: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    resolution_route: Mapped[str | None] = mapped_column(String(30), nullable=True)
    injection_flagged: Mapped[bool] = mapped_column(default=False, nullable=False)
