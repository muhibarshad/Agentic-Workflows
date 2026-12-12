"""KPI, reporting, cost and evaluation APIs (Phase 10)."""

from fastapi import APIRouter, Query

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.observability.cost_tracker import CostTracker
from app.observability.traces import recent_spans
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Evaluations"])


@router.get("/kpis")
async def kpis(ctx: WorkspaceCtx, db: DbSession):
    return await AnalyticsService(db, ctx.workspace_id).compute_kpis()


@router.post(
    "/report", summary="Compute KPIs, snapshot them, detect anomalies, summarize"
)
async def report(ctx: WorkspaceCtx, db: DbSession):
    return await AnalyticsService(db, ctx.workspace_id).report(persist=True)


@router.get("/kpis/{name}/history")
async def kpi_history(
    name: str, ctx: WorkspaceCtx, db: DbSession, limit: int = Query(60, le=365)
):
    return await AnalyticsService(db, ctx.workspace_id).kpi_history(name, limit)


@router.get("/costs")
async def costs(ctx: WorkspaceCtx, db: DbSession):
    return await CostTracker(db, ctx.workspace_id).totals()


@router.get("/traces", summary="Recent in-process spans (PII-redacted)")
async def traces(ctx: AdminCtx, limit: int = Query(100, le=500)):
    return list(recent_spans)[-limit:]


@router.post("/evaluations/run", summary="Run the golden evaluation suites (offline)")
async def run_evaluations(ctx: AdminCtx, suite: str | None = None):
    from app.evaluations.runner import run_all

    return await run_all(suites=[suite] if suite else None, write_reports=False)
