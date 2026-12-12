"""
Per-workspace agent configuration (Phase 3).

Agent *code* lives in ``app/agents`` (registry). This table only stores
per-tenant overrides: enabled flag, version pin and config knobs.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class AgentConfig(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "agent_configs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "agent_name", name="uq_agent_config_name"),
    )

    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    config: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
