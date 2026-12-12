"""
Concrete workspace-scoped repositories for the AetherOS business domain.

Kept in one module because each is a thin declaration on top of
``WorkspaceScopedRepository``; domain queries that need more than generic
filtering get a method here.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select

from app.models import (
    AgentConfig,
    ApiKey,
    ApprovalRequest,
    AuditEvent,
    Campaign,
    Customer,
    CustomerSegment,
    ExternalAgent,
    FollowUpTask,
    Goal,
    KnowledgeChunk,
    KnowledgeSource,
    KPIRecord,
    Lead,
    MemoryEntry,
    OutboundMessage,
    PolicyDecision,
    Product,
    SupportTicket,
    ToolCall,
    UsageRecord,
    WorkflowCheckpoint,
    WorkflowRun,
)
from app.repositories.base import WorkspaceScopedRepository


class ProductRepository(WorkspaceScopedRepository[Product]):
    model = Product

    async def search(
        self,
        query: str | None = None,
        active_only: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Product]:
        stmt = self._base()
        if active_only:
            stmt = stmt.where(Product.is_active.is_(True))
        if query:
            like = f"%{query.lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(Product.name).like(like),
                    func.lower(Product.sku).like(like),
                )
            )
        stmt = stmt.order_by(Product.name).limit(limit).offset(offset)
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_many(self, ids: list[UUID]) -> list[Product]:
        if not ids:
            return []
        stmt = self._base().where(Product.id.in_(ids))
        return list((await self.session.execute(stmt)).scalars().all())


class CustomerSegmentRepository(WorkspaceScopedRepository[CustomerSegment]):
    model = CustomerSegment


class CustomerRepository(WorkspaceScopedRepository[Customer]):
    model = Customer


class KnowledgeSourceRepository(WorkspaceScopedRepository[KnowledgeSource]):
    model = KnowledgeSource


class KnowledgeChunkRepository(WorkspaceScopedRepository[KnowledgeChunk]):
    model = KnowledgeChunk

    async def all_chunks(self, limit: int = 5000) -> list[KnowledgeChunk]:
        stmt = self._base().limit(limit)
        return list((await self.session.execute(stmt)).scalars().all())

    async def delete_for_source(self, source_id: UUID) -> None:
        for chunk in await self.list(limit=10_000, source_id=source_id):
            await self.session.delete(chunk)
        await self.session.flush()


class LeadRepository(WorkspaceScopedRepository[Lead]):
    model = Lead


class FollowUpTaskRepository(WorkspaceScopedRepository[FollowUpTask]):
    model = FollowUpTask


class CampaignRepository(WorkspaceScopedRepository[Campaign]):
    model = Campaign


class SupportTicketRepository(WorkspaceScopedRepository[SupportTicket]):
    model = SupportTicket


class GoalRepository(WorkspaceScopedRepository[Goal]):
    model = Goal


class AgentConfigRepository(WorkspaceScopedRepository[AgentConfig]):
    model = AgentConfig


class WorkflowRunRepository(WorkspaceScopedRepository[WorkflowRun]):
    model = WorkflowRun


class WorkflowCheckpointRepository(WorkspaceScopedRepository[WorkflowCheckpoint]):
    model = WorkflowCheckpoint

    async def latest(self, run_id: UUID) -> WorkflowCheckpoint | None:
        stmt = (
            self._base()
            .where(WorkflowCheckpoint.run_id == run_id)
            .order_by(WorkflowCheckpoint.sequence.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def for_run(self, run_id: UUID) -> list[WorkflowCheckpoint]:
        stmt = (
            self._base()
            .where(WorkflowCheckpoint.run_id == run_id)
            .order_by(WorkflowCheckpoint.sequence.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())


class ApprovalRepository(WorkspaceScopedRepository[ApprovalRequest]):
    model = ApprovalRequest

    async def pending_expired(self, now: datetime) -> list[ApprovalRequest]:
        stmt = self._base().where(
            ApprovalRequest.status == "pending", ApprovalRequest.expires_at < now
        )
        return list((await self.session.execute(stmt)).scalars().all())


class PolicyDecisionRepository(WorkspaceScopedRepository[PolicyDecision]):
    model = PolicyDecision


class AuditEventRepository(WorkspaceScopedRepository[AuditEvent]):
    model = AuditEvent

    async def last(self) -> AuditEvent | None:
        stmt = self._base().order_by(AuditEvent.sequence.desc()).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def ordered(self) -> list[AuditEvent]:
        stmt = self._base().order_by(AuditEvent.sequence.asc())
        return list((await self.session.execute(stmt)).scalars().all())


class MemoryRepository(WorkspaceScopedRepository[MemoryEntry]):
    model = MemoryEntry

    async def active(
        self,
        category: str | None = None,
        scope_key: str | None = None,
        limit: int = 200,
    ) -> list[MemoryEntry]:
        stmt = self._base().where(MemoryEntry.status == "active")
        if category:
            stmt = stmt.where(MemoryEntry.category == category)
        if scope_key:
            stmt = stmt.where(MemoryEntry.scope_key == scope_key)
        stmt = stmt.order_by(MemoryEntry.created_at.desc()).limit(limit)
        return list((await self.session.execute(stmt)).scalars().all())


class KPIRepository(WorkspaceScopedRepository[KPIRecord]):
    model = KPIRecord

    async def history(self, name: str, limit: int = 30) -> list[KPIRecord]:
        stmt = (
            self._base()
            .where(KPIRecord.name == name)
            .order_by(KPIRecord.created_at.desc())
            .limit(limit)
        )
        rows = list((await self.session.execute(stmt)).scalars().all())
        return list(reversed(rows))


class UsageRepository(WorkspaceScopedRepository[UsageRecord]):
    model = UsageRecord

    async def totals(self) -> dict:
        stmt = select(
            func.count(UsageRecord.id),
            func.coalesce(func.sum(UsageRecord.cost_usd), 0.0),
            func.coalesce(
                func.sum(UsageRecord.input_tokens + UsageRecord.output_tokens), 0
            ),
            func.coalesce(func.avg(UsageRecord.latency_ms), 0.0),
        ).where(UsageRecord.workspace_id == self.workspace_id)
        count, cost, tokens, latency = (await self.session.execute(stmt)).one()
        return {
            "calls": int(count),
            "cost_usd": float(cost),
            "tokens": int(tokens),
            "avg_latency_ms": float(latency),
        }


class ToolCallRepository(WorkspaceScopedRepository[ToolCall]):
    model = ToolCall


class OutboundMessageRepository(WorkspaceScopedRepository[OutboundMessage]):
    model = OutboundMessage


class ApiKeyRepository(WorkspaceScopedRepository[ApiKey]):
    model = ApiKey


class ExternalAgentRepository(WorkspaceScopedRepository[ExternalAgent]):
    model = ExternalAgent
