"""
CRM adapters (Phase 9). The built-in CRM is AetherOS's own ``leads`` table;
``upsert_lead`` is idempotent on (workspace, idempotency_key) and falls back
to matching by email so retries never duplicate contacts.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Lead
from app.repositories.domain import LeadRepository


class CRMAdapter(ABC):
    provider: str

    @abstractmethod
    async def upsert_lead(
        self, data: dict, idempotency_key: str
    ) -> tuple[Lead, bool]: ...

    @abstractmethod
    async def update_lead(self, lead_id: UUID, fields: dict) -> Lead | None: ...


class BuiltinCRMAdapter(CRMAdapter):
    provider = "builtin"

    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.repo = LeadRepository(db, workspace_id)

    async def upsert_lead(self, data, idempotency_key):
        existing = await self.repo.get_by(idempotency_key=idempotency_key)
        if existing is None and data.get("email"):
            existing = await self.repo.get_by(email=data["email"])
        if existing is not None:
            return existing, False
        lead = await self.repo.create(
            commit=False, idempotency_key=idempotency_key, **data
        )
        return lead, True

    async def update_lead(self, lead_id, fields):
        lead = await self.repo.get(lead_id)
        if lead is None:
            return None
        return await self.repo.update(lead, commit=False, **fields)


def get_crm_adapter(db: AsyncSession, workspace_id: UUID) -> CRMAdapter:
    return BuiltinCRMAdapter(db, workspace_id)
