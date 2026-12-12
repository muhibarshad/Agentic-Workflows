"""
Email adapters. ``SimulatedEmailAdapter`` (default) stores messages in
``outbound_messages``; ``SMTPEmailAdapter`` is a placeholder that refuses to
run until configured — no external call ever happens by accident.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ExternalServiceError
from app.repositories.domain import OutboundMessageRepository


class EmailAdapter(ABC):
    provider: str

    @abstractmethod
    async def send(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        idempotency_key: str,
        related_type: str | None = None,
        related_id: str | None = None,
    ) -> dict: ...


class SimulatedEmailAdapter(EmailAdapter):
    provider = "simulated"

    def __init__(self, db: AsyncSession, workspace_id: UUID, channel: str = "email"):
        self.repo = OutboundMessageRepository(db, workspace_id)
        self.channel = channel

    async def send(
        self,
        recipients,
        subject,
        body,
        idempotency_key,
        related_type=None,
        related_id=None,
    ):
        existing = await self.repo.get_by(idempotency_key=idempotency_key)
        if existing:
            return {
                "message_id": str(existing.id),
                "status": existing.status,
                "deduplicated": True,
            }
        msg = await self.repo.create(
            commit=False,
            channel=self.channel,
            provider=self.provider,
            recipients=recipients,
            subject=subject,
            body=body,
            status="sent",
            related_type=related_type,
            related_id=related_id,
            idempotency_key=idempotency_key,
        )
        return {
            "message_id": str(msg.id),
            "status": "sent",
            "recipients": len(recipients),
            "deduplicated": False,
        }


class SMTPEmailAdapter(EmailAdapter):  # pragma: no cover - placeholder
    provider = "smtp"

    async def send(self, *args, **kwargs):
        raise ExternalServiceError("SMTP adapter is not configured (offline mode)")


def get_email_adapter(
    db: AsyncSession, workspace_id: UUID, integrations: dict | None = None
) -> EmailAdapter:
    provider = ((integrations or {}).get("email") or {}).get("provider", "simulated")
    if provider == "smtp":
        return SMTPEmailAdapter()
    return SimulatedEmailAdapter(db, workspace_id)
