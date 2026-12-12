"""
Tool-call ledger (Phase 6/11) — audit + idempotency for every tool call.

``idempotency_key`` is unique per workspace: replaying the same call (e.g.
a workflow retry after a crash) returns the stored result instead of
executing the side effect twice.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Float, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class ToolCall(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "tool_calls"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "idempotency_key", name="uq_tool_calls_idempotency"
        ),
    )

    workflow_run_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    arguments: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    result: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
