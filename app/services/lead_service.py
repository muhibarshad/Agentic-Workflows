"""Lead lifecycle: capture, enrichment, BANT scoring, routing (Phase 5/9)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.sales_agent import SalesAgent
from app.core.exceptions import NotFoundError
from app.memory.context_assembler import ContextAssembler
from app.models import Lead
from app.repositories.domain import FollowUpTaskRepository, LeadRepository
from app.schemas.lead import LeadCreate, LeadUpdate
from app.services.workflow_service import WorkflowService
from app.workflows.lead_to_sale import _lead_dict


class LeadService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = LeadRepository(db, workspace_id)

    async def get(self, lead_id: UUID) -> Lead:
        lead = await self.repo.get(lead_id)
        if lead is None:
            raise NotFoundError("Lead not found")
        return lead

    async def create(
        self, data: LeadCreate, user_id: UUID | None
    ) -> tuple[Lead, object | None]:
        payload = data.model_dump(
            exclude={"auto_process"}, exclude_none=True, mode="json"
        )
        if data.auto_process:
            run = await WorkflowService(self.db, self.workspace_id).start(
                "lead_to_sale", {"lead": payload}, user_id=user_id
            )
            lead_id = (run.state.get("lead") or {}).get("id")
            if lead_id:
                return await self.get(UUID(lead_id)), run
        lead = await self.repo.create(**data.model_dump(exclude={"auto_process"}))
        return lead, None

    async def process(self, lead_id: UUID, user_id: UUID | None):
        await self.get(lead_id)
        return await WorkflowService(self.db, self.workspace_id).start(
            "lead_to_sale", {"lead_id": str(lead_id)}, user_id=user_id
        )

    async def score_preview(self, lead_id: UUID) -> dict:
        lead = await self.get(lead_id)
        context, _ = await ContextAssembler(self.db, self.workspace_id).assemble(
            include_memory=False
        )
        result = await SalesAgent().qualify(_lead_dict(lead), context)
        o = result.output
        return {
            k: o[k]
            for k in ("score", "qualification", "route", "escalate", "enrichment")
        } | {"breakdown": o["breakdown"]}

    async def list(self, status=None, qualification=None, limit=50, offset=0):
        items = await self.repo.list(
            limit=limit, offset=offset, status=status, qualification=qualification
        )
        return items, await self.repo.count(status=status, qualification=qualification)

    async def update(self, lead_id: UUID, data: LeadUpdate) -> Lead:
        return await self.repo.update(
            await self.get(lead_id), **data.model_dump(exclude_unset=True)
        )

    async def delete(self, lead_id: UUID) -> None:
        await self.repo.delete(await self.get(lead_id))

    async def followups(self, lead_id: UUID | None = None, limit: int = 100):
        return await FollowUpTaskRepository(self.db, self.workspace_id).list(
            limit=limit, lead_id=lead_id
        )
