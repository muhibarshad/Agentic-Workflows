"""Analytics agent (Phase 5/10): anomaly detection + executive summaries."""

from __future__ import annotations

import statistics

from app.agents.base import AgentResult, BaseAgent

HIGHER_IS_BETTER = {
    "leads_total": True,
    "hot_lead_ratio": True,
    "avg_lead_score": True,
    "support_auto_resolution_rate": True,
    "workflow_completion_rate": True,
    "campaigns_active": True,
    "gross_margin_percent": True,
    "approval_rate": True,
    "escalation_rate": False,
    "low_stock_items": False,
    "cost_per_run_usd": False,
    "pending_approvals": False,
    "open_tickets": False,
    "stockout_rate": False,
}


def detect_anomalies(
    history: dict[str, list[float]],
    current: dict[str, float],
    z_threshold: float = 2.0,
    min_points: int = 4,
) -> list[dict]:
    anomalies = []
    for name, value in current.items():
        series = [v for v in history.get(name, []) if v is not None]
        if len(series) < min_points:
            continue
        mean = statistics.fmean(series)
        stdev = statistics.pstdev(series)
        if stdev == 0:
            if value != mean:
                z = float("inf")
            else:
                continue
        else:
            z = (value - mean) / stdev
        if abs(z) >= z_threshold:
            better = HIGHER_IS_BETTER.get(name, True)
            good = (z > 0) == better
            anomalies.append(
                {
                    "kpi": name,
                    "value": value,
                    "baseline_mean": round(mean, 4),
                    "z_score": round(z, 2) if z != float("inf") else 99.0,
                    "direction": "up" if z > 0 else "down",
                    "severity": (
                        "info" if good else ("high" if abs(z) >= 3 else "medium")
                    ),
                }
            )
    return anomalies


class AnalyticsAgent(BaseAgent):
    name = "analytics"
    description = "Metrics, anomaly detection and executive summaries."
    department = "analytics"
    allowed_tools = frozenset({"generate_kpi_report", "list_products", "list_leads"})

    async def run(self, task, context):
        kpis: dict = task.get("kpis", {})
        history: dict = task.get("history", {})
        anomalies = detect_anomalies(
            history, {k: v for k, v in kpis.items() if isinstance(v, (int, float))}
        )
        recs = []
        if kpis.get("low_stock_items", 0) > 0:
            recs.append(
                f"Restock {int(kpis['low_stock_items'])} low-stock product(s) before the next campaign."
            )
        if kpis.get("pending_approvals", 0) > 0:
            recs.append(
                f"Review {int(kpis['pending_approvals'])} pending approval(s) to unblock workflows."
            )
        if kpis.get("hot_lead_ratio", 0) < 0.2 and kpis.get("leads_total", 0) >= 5:
            recs.append(
                "Hot-lead ratio is low — tighten campaign targeting or qualify earlier."
            )
        if kpis.get("escalation_rate", 0) > 0.3:
            recs.append(
                "Over 30% of tickets escalate — add FAQ/policy docs to the knowledge base."
            )
        if kpis.get("open_tickets", 0) > 10:
            recs.append(
                "Support backlog is growing — enable auto-send for low-risk replies."
            )
        if not recs:
            recs.append(
                "Operations look healthy — consider scaling the best-performing campaign."
            )
        bad = [a for a in anomalies if a["severity"] != "info"]
        lines = [
            f"Executive summary for {context.business_name}:",
            f"- Leads: {int(kpis.get('leads_total', 0))} total, {kpis.get('hot_lead_ratio', 0):.0%} hot, avg score {kpis.get('avg_lead_score', 0):.0f}.",
            f"- Campaigns: {int(kpis.get('campaigns_active', 0))} active, {int(kpis.get('campaigns_total', 0))} total.",
            f"- Support: {int(kpis.get('tickets_total', 0))} tickets, {kpis.get('support_auto_resolution_rate', 0):.0%} auto-resolved, {kpis.get('escalation_rate', 0):.0%} escalated.",
            f"- Inventory: {int(kpis.get('low_stock_items', 0))} low-stock items, gross margin {kpis.get('gross_margin_percent', 0):.1f}%.",
            f"- Automation: {kpis.get('workflow_completion_rate', 0):.0%} workflow completion, ${kpis.get('cost_per_run_usd', 0):.4f} per run.",
        ]
        if bad:
            lines.append(
                "- Anomalies: "
                + "; ".join(
                    f"{a['kpi']} {a['direction']} (z={a['z_score']})" for a in bad
                )
            )
        return AgentResult(
            agent=self.name,
            output={
                "summary": "\n".join(lines),
                "anomalies": anomalies,
                "recommendations": recs,
            },
        )
