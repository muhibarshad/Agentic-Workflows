"""WhatsApp / SMS adapters — simulated by default (Phase 9)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.email import SimulatedEmailAdapter


class SimulatedMessagingAdapter(SimulatedEmailAdapter):
    provider = "simulated"

    def __init__(self, db: AsyncSession, workspace_id: UUID, channel: str = "whatsapp"):
        super().__init__(db, workspace_id, channel=channel)


def get_messaging_adapter(
    db: AsyncSession, workspace_id: UUID, channel: str = "whatsapp"
):
    return SimulatedMessagingAdapter(db, workspace_id, channel)
