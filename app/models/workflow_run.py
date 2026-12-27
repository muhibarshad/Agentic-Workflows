"""
Workflow runs + checkpoints (Phase 3).

A run is one execution of a workflow graph. After EVERY node the engine
writes a ``WorkflowCheckpoint`` (full state snapshot + the next node), so a
run can resume after a crash, a deploy, or a human-approval pause.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class WorkflowRunStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    WAITING_INPUT = "waiting_input"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"  # stopped by policy / quality gate (not an error)
    CANCELLED = "cancelled"


class WorkflowRun(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "workflow_runs"

    workflow_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workflow_version: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=WorkflowRunStatus.PENDING.value, index=True
    )
    input: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    state: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    current_node: Mapped[str | None] = mapped_column(String(64), nullable=True)
    next_node: Mapped[str | None] = mapped_column(String(64), nullable=True)
    interrupt: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    steps_executed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )
    started_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)


class WorkflowCheckpoint(
    UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base
):
    __tablename__ = "workflow_checkpoints"

    run_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workflow_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    node: Mapped[str] = mapped_column(String(64), nullable=False)
    next_node: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    state: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
