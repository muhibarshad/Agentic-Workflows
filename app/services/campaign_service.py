"""Campaign orchestration (Phase 5): agent-generated drafts, quality gate,
approval-gated publishing, and approval invalidation on edits."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.marketing_agent import MarketingAgent
from app.agents.quality_agent import QualityAgent
from app.core.exceptions import ConflictError, NotFoundError
from app.memory.context_assembler import ContextAssembler
from app.models import Campaign
from app.models.approval_request import ApprovalStatus
from app.models.campaign import CampaignStatus
from app.repositories.domain import ApprovalRepository, CampaignRepository
from app.schemas.campaign import CampaignCreate, CampaignGenerateRequest, CampaignUpdate
from app.services.audit_service import AuditService
from app.tools.executor import ToolExecutor, ToolOutcome


class CampaignService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = CampaignRepository(db, workspace_id)

    async def get(self, campaign_id: UUID) -> Campaign:
        c = await self.repo.get(campaign_id)
        if c is None:
            raise NotFoundError("Campaign not found")
        return c

    async def list(self, status=None, limit=50, offset=0):
        return await self.repo.list(
            limit=limit, offset=offset, status=status
        ), await self.repo.count(status=status)

    async def _draft(self, args: dict, agent: str = "user") -> ToolOutcome:
        return await ToolExecutor(self.db, self.workspace_id).call(
            agent, "create_campaign_draft", args
        )

    async def create(self, data: CampaignCreate) -> ToolOutcome:
        return await self._draft(data.model_dump(mode="json"))

    async def generate(
        self, req: CampaignGenerateRequest
    ) -> tuple[ToolOutcome | None, dict, dict]:
        context, _ = await ContextAssembler(self.db, self.workspace_id).assemble(
            include_memory=False
        )
        task = req.model_dump(mode="json")
        result = await MarketingAgent().run(task, context)
        campaign = result.output["campaign"]
        quality = (await QualityAgent().run({"campaign": campaign}, context)).output
        if not quality["passed"]:
            return None, result.output, quality
        outcome = await ToolExecutor(self.db, self.workspace_id).call(
            "marketing", "create_campaign_draft", campaign
        )
        return outcome, result.output, quality

    async def update(self, campaign_id: UUID, data: CampaignUpdate) -> Campaign:
        campaign = await self.get(campaign_id)
        if campaign.status not in (
            CampaignStatus.DRAFT.value,
            CampaignStatus.PENDING_APPROVAL.value,
            CampaignStatus.PAUSED.value,
        ):
            raise ConflictError(f"Cannot edit a campaign that is {campaign.status}")
        changes = data.model_dump(exclude_unset=True)
        campaign = await self.repo.update(campaign, **changes)
        if {"budget", "discount_percent"} & set(changes):
            await self._invalidate_publish_approvals(campaign_id)
        return campaign

    async def _invalidate_publish_approvals(self, campaign_id: UUID) -> int:
        repo = ApprovalRepository(self.db, self.workspace_id)
        count = 0
        for a in await repo.list(limit=500, action="publish_campaign"):
            if a.arguments.get("campaign_id") == str(campaign_id) and a.status in (
                ApprovalStatus.PENDING.value,
                ApprovalStatus.APPROVED.value,
            ):
                a.status = ApprovalStatus.INVALIDATED.value
                count += 1
        if count:
            await AuditService(self.db, self.workspace_id).record(
                "approval.invalidated",
                resource_type="campaign",
                resource_id=str(campaign_id),
                payload={"reason": "campaign arguments changed", "count": count},
                commit=False,
            )
            campaign = await self.get(campaign_id)
            if campaign.status == CampaignStatus.PENDING_APPROVAL.value:
                campaign.status = CampaignStatus.DRAFT.value
            await self.db.commit()
        return count

    async def publish(
        self, campaign_id: UUID, approval_id: UUID | None = None
    ) -> ToolOutcome:
        campaign = await self.get(campaign_id)
        args = {
            "campaign_id": str(campaign.id),
            "budget": str(campaign.budget),
            "discount_percent": str(campaign.discount_percent),
        }
        outcome = await ToolExecutor(self.db, self.workspace_id).call(
            "user", "publish_campaign", args, approval_id=approval_id
        )
        if outcome.status == "approval_required":
            campaign.status = CampaignStatus.PENDING_APPROVAL.value
            await self.db.commit()
        return outcome

    async def set_status(self, campaign_id: UUID, status: CampaignStatus) -> Campaign:
        campaign = await self.get(campaign_id)
        allowed = {
            CampaignStatus.PAUSED: {CampaignStatus.ACTIVE.value},
            CampaignStatus.ACTIVE: {CampaignStatus.PAUSED.value},
            CampaignStatus.COMPLETED: {
                CampaignStatus.ACTIVE.value,
                CampaignStatus.PAUSED.value,
            },
            CampaignStatus.CANCELLED: {
                CampaignStatus.DRAFT.value,
                CampaignStatus.PENDING_APPROVAL.value,
                CampaignStatus.PAUSED.value,
            },
        }
        if campaign.status not in allowed.get(status, set()):
            raise ConflictError(
                f"Cannot move campaign from {campaign.status} to {status.value}"
            )
        return await self.repo.update(campaign, status=status.value)
