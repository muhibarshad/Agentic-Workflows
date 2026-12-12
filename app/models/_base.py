"""
Shared column types + mixins for AetherOS domain models.

Why a mixin file?
  Every business table (products, leads, campaigns, approvals, ...) needs the
  same three things: a UUID primary key, a ``workspace_id`` tenant FK and
  created/updated timestamps. Repeating them in 20 files is how tenant
  isolation bugs creep in (one table forgets ``index=True`` or ``CASCADE``).

``JSONType`` renders as JSONB on PostgreSQL and plain JSON on SQLite, so the
in-memory SQLite test-suite keeps working without a Postgres server.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    """Timezone-aware 'now' — always use this, never naive datetimes."""
    return datetime.now(timezone.utc)


def ensure_aware(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC so comparisons work."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class WorkspaceScopedMixin:
    """Tenant boundary — every row belongs to exactly one workspace."""

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
