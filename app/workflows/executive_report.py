"""Executive report workflow: KPIs -> anomalies -> summary -> memory."""

from __future__ import annotations

from app.memory.provenance import SourceType
from app.services.analytics_service import AnalyticsService
from app.workflows.base import register_workflow
from app.workflows.engine import END, StateGraph


async def collect(state, rt):
    report = await AnalyticsService(rt.db, rt.workspace_id).report(persist=True)
    return {"analytics": report}


async def store(state, rt):
    a = state["analytics"]
    await rt.memory.write(
        "session",
        "executive_report:latest",
        a["summary"],
        SourceType.WORKFLOW,
        created_by="analytics",
        workflow_run_id=rt.run_id,
        commit=True,
    )
    focus = (state.get("input") or {}).get("focus")
    return {
        "report": {
            "summary": a["summary"],
            "anomalies": a["anomalies"],
            "recommendations": a["recommendations"],
            "kpis": a["kpis"],
            "focus": focus,
        }
    }


@register_workflow(
    "executive_report", "1.0", "Weekly KPI + anomaly + recommendations report"
)
def build_graph() -> StateGraph:
    g = StateGraph("executive_report", "1.0", "Executive report")
    g.add_node("collect", collect)
    g.add_node("store", store)
    g.set_entry_point("collect")
    g.add_edge("collect", "store")
    g.add_edge("store", END)
    return g
