"""
KPI calculation, anomaly detection and executive reporting (Phase 10).

KPIs are computed live from business tables with SQL aggregates, snapshotted
into ``kpi_records`` (history for anomaly detection), and summarized by the
AnalyticsAgent.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.analytics_agent import AnalyticsAgent
from app.agents.base import AgentContext
from app.models import (
    ApprovalRequest,
    Campaign,
    FollowUpTask,
    Lead,
    OutboundMessage,
    Product,
    SupportTicket,
    ToolCall,
    WorkflowRun,
)
from app.models._base import ensure_aware
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import KPIRepository, UsageRepository

KPI_UNITS = {
    "hot_lead_ratio": "ratio",
    "support_auto_resolution_rate": "ratio",
    "escalation_rate": "ratio",
    "workflow_completion_rate": "ratio",
    "approval_rate": "ratio",
    "human_correction_rate": "ratio",
    "stockout_rate": "ratio",
    "gross_margin_percent": "percent",
    "cost_per_run_usd": "usd",
    "cost_total_usd": "usd",
    "lead_response_time_minutes": "minutes",
    "avg_workflow_duration_ms": "ms",
}


class AnalyticsService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.kpi_repo = KPIRepository(db, workspace_id)

    async def _group_count(self, model, column) -> dict[str, int]:
        stmt = (
            select(column, func.count())
            .where(model.workspace_id == self.workspace_id)
            .group_by(column)
        )
        return {str(k): int(v) for k, v in (await self.db.execute(stmt)).all()}

    async def _scalar(self, stmt):
        return (await self.db.execute(stmt)).scalar()

    async def compute_kpis(self) -> dict[str, float]:
        ws = self.workspace_id
        k: dict[str, float] = {}

        leads_by_q = await self._group_count(Lead, Lead.qualification)
        leads_by_status = await self._group_count(Lead, Lead.status)
        leads_total = sum(leads_by_status.values())
        k["leads_total"] = leads_total
        k["hot_lead_ratio"] = (
            round(leads_by_q.get("hot", 0) / leads_total, 4) if leads_total else 0.0
        )
        k["avg_lead_score"] = round(
            float(
                await self._scalar(
                    select(func.coalesce(func.avg(Lead.score), 0)).where(
                        Lead.workspace_id == ws
                    )
                )
            ),
            2,
        )
        k["leads_escalated"] = leads_by_status.get("escalated", 0)

        camp = await self._group_count(Campaign, Campaign.status)
        k["campaigns_total"] = sum(camp.values())
        k["campaigns_active"] = camp.get("active", 0)
        k["campaigns_draft"] = camp.get("draft", 0)

        routes = await self._group_count(SupportTicket, SupportTicket.resolution_route)
        tstatus = await self._group_count(SupportTicket, SupportTicket.status)
        tickets = sum(tstatus.values())
        routed = sum(v for key, v in routes.items() if key != "None")
        k["tickets_total"] = tickets
        k["open_tickets"] = (
            tstatus.get("open", 0)
            + tstatus.get("drafted", 0)
            + tstatus.get("pending_review", 0)
        )
        k["support_auto_resolution_rate"] = (
            round(routes.get("auto_send", 0) / routed, 4) if routed else 0.0
        )
        k["escalation_rate"] = (
            round(routes.get("escalate", 0) / routed, 4) if routed else 0.0
        )

        products = (
            (
                await self.db.execute(
                    select(Product).where(
                        Product.workspace_id == ws, Product.is_active.is_(True)
                    )
                )
            )
            .scalars()
            .all()
        )
        k["products_total"] = len(products)
        k["low_stock_items"] = sum(1 for p in products if p.is_low_stock)
        k["stockout_rate"] = (
            round(sum(1 for p in products if p.stock_quantity <= 0) / len(products), 4)
            if products
            else 0.0
        )
        k["gross_margin_percent"] = (
            round(sum(p.margin_percent for p in products) / len(products), 2)
            if products
            else 0.0
        )
        k["inventory_value"] = round(
            sum(float(p.cost) * p.stock_quantity for p in products), 2
        )

        runs = await self._group_count(WorkflowRun, WorkflowRun.status)
        finished = (
            runs.get("completed", 0) + runs.get("failed", 0) + runs.get("blocked", 0)
        )
        k["workflow_runs_total"] = sum(runs.values())
        k["workflow_completion_rate"] = (
            round(runs.get("completed", 0) / finished, 4) if finished else 0.0
        )
        k["avg_workflow_duration_ms"] = round(
            float(
                await self._scalar(
                    select(func.coalesce(func.avg(WorkflowRun.duration_ms), 0)).where(
                        WorkflowRun.workspace_id == ws,
                        WorkflowRun.status == "completed",
                    )
                )
            ),
            2,
        )

        appr = await self._group_count(ApprovalRequest, ApprovalRequest.status)
        decided = (
            appr.get("approved", 0) + appr.get("consumed", 0) + appr.get("rejected", 0)
        )
        k["pending_approvals"] = appr.get("pending", 0) + appr.get("escalated", 0)
        k["approval_rate"] = (
            round((appr.get("approved", 0) + appr.get("consumed", 0)) / decided, 4)
            if decided
            else 0.0
        )
        k["human_correction_rate"] = (
            round(appr.get("rejected", 0) / decided, 4) if decided else 0.0
        )

        usage = await UsageRepository(self.db, ws).totals()
        k["cost_total_usd"] = round(usage["cost_usd"], 6)
        k["tokens_total"] = usage["tokens"]
        k["cost_per_run_usd"] = (
            round(usage["cost_usd"] / k["workflow_runs_total"], 6)
            if k["workflow_runs_total"]
            else 0.0
        )

        k["tool_calls_total"] = int(
            await self._scalar(
                select(func.count())
                .select_from(ToolCall)
                .where(ToolCall.workspace_id == ws)
            )
        )
        k["messages_sent"] = int(
            await self._scalar(
                select(func.count())
                .select_from(OutboundMessage)
                .where(OutboundMessage.workspace_id == ws)
            )
        )

        # lead response time: lead created -> first follow-up task
        pairs = (
            await self.db.execute(
                select(Lead.created_at, func.min(FollowUpTask.created_at))
                .join(FollowUpTask, FollowUpTask.lead_id == Lead.id)
                .where(Lead.workspace_id == ws)
                .group_by(Lead.id, Lead.created_at)
            )
        ).all()
        deltas = [
            (ensure_aware(f) - ensure_aware(c)).total_seconds() / 60
            for c, f in pairs
            if c and f
        ]
        k["lead_response_time_minutes"] = (
            round(sum(deltas) / len(deltas), 2) if deltas else 0.0
        )
        return k

    async def history(
        self, names: list[str], limit: int = 30
    ) -> dict[str, list[float]]:
        return {
            n: [r.value for r in await self.kpi_repo.history(n, limit)] for n in names
        }

    async def snapshot(
        self, kpis: dict[str, float], targets: dict | None = None
    ) -> None:
        for name, value in kpis.items():
            await self.kpi_repo.create(
                commit=False,
                name=name,
                value=float(value),
                target=(targets or {}).get(name),
                unit=KPI_UNITS.get(name),
                period="snapshot",
            )
        await self.db.commit()

    async def report(self, persist: bool = True) -> dict:
        kpis = await self.compute_kpis()
        hist = await self.history(list(kpis))
        profile = await BusinessRepository(self.db).get_by_workspace_id(
            self.workspace_id
        )
        ctx = AgentContext(
            str(self.workspace_id),
            business={
                "business_name": profile.business_name if profile else "Business"
            },
        )
        result = await AnalyticsAgent().run({"kpis": kpis, "history": hist}, ctx)
        targets = {}
        goals = (profile.goals if profile else {}) or {}
        if goals.get("monthly_lead_target"):
            targets["leads_total"] = float(goals["monthly_lead_target"])
        if persist:
            await self.snapshot(kpis, targets)
        return {"kpis": kpis, "targets": targets, **result.output}

    async def kpi_history(self, name: str, limit: int = 60) -> list[dict]:
        return [
            {
                "value": r.value,
                "target": r.target,
                "recorded_at": r.created_at.isoformat(),
            }
            for r in await self.kpi_repo.history(name, limit)
        ]
