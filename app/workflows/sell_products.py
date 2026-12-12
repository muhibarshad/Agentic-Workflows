"""
"Sell my products" workflow (Phase 3/5).

[START] -> load_context -> parse_goal
  parse_goal --clarify--> ask_clarification (WAIT FOR HUMAN) -> parse_goal
  parse_goal --ok--> risk_assessment -> supervisor (inventory || marketing -> sales)
  -> quality_check --blocked--> END
  -> build_actions -> execute_actions (WAIT FOR APPROVAL on publish / bulk email)
  -> calculate_kpis -> generate_report -> [END]
"""

from __future__ import annotations

from app.agents.planner_agent import PlannerAgent
from app.agents.quality_agent import QualityAgent
from app.agents.supervisor_agent import SupervisorAgent
from app.memory.provenance import SourceType
from app.models import Customer
from app.policies.engine import policy_engine
from app.services.analytics_service import AnalyticsService
from app.workflows.base import context_from_state, execute_actions, register_workflow
from app.workflows.common import load_context_node, record_usage
from app.workflows.engine import END, Interrupt, RetryPolicy, StateGraph, WorkflowAbort


async def parse_goal(state, rt):
    inp = state.get("input", {})
    if inp.get("plan") and not state.get("answers"):
        return {"plan": inp["plan"], "needs_clarification": False}
    result = await PlannerAgent().run(
        {
            "goal": inp.get("goal", ""),
            "answers": state.get("answers", {}),
            "intent_override": "sell_products",
        },
        context_from_state(state),
    )
    if not result.success:
        raise WorkflowAbort("blocked", f"Planner refused goal: {result.error}")
    await record_usage(rt, result)
    return {
        "plan": result.output["plan"],
        "needs_clarification": result.output["needs_clarification"],
    }


async def ask_clarification(state, rt):
    if rt.resume:
        return {
            "answers": {**state.get("answers", {}), **rt.resume},
            "needs_clarification": False,
        }
    blocking = [q for q in state["plan"]["clarifying_questions"] if q["blocking"]]
    raise Interrupt("input", {"questions": blocking})


async def risk_assessment(state, rt):
    ctx = context_from_state(state)
    slots = state["plan"]["slots"]
    checks = [
        policy_engine.evaluate(
            tool,
            {
                "budget": slots.get("budget", 0),
                "discount_percent": slots.get("discount_percent", 0),
            },
            ctx.policies,
            agent="marketing",
        ).to_dict()
        for tool in ("create_campaign_draft", "publish_campaign")
    ]
    if any(c["decision"] == "deny" for c in checks):
        raise WorkflowAbort(
            "blocked",
            "Plan violates business policy: "
            + "; ".join(r for c in checks for r in c["reasons"]),
            {"risk": {"checks": checks}},
        )
    return {"risk": {"plan_risk": state["plan"]["risk_level"], "checks": checks}}


async def supervisor(state, rt):
    result = await SupervisorAgent().run(
        {"plan": state["plan"]}, context_from_state(state)
    )
    for sub in result.output["results"].values():
        for usage in sub.get("usage", []):
            from app.llm.structured import Usage

            await rt.cost.record(sub["agent"], Usage(**usage), rt.run_id)
    if not result.success:
        raise WorkflowAbort(
            "failed", "All specialist agents failed", {"supervisor": result.output}
        )
    return {
        "supervisor": result.output,
        "proposed_actions": [a.to_dict() for a in result.actions],
    }


async def quality_check(state, rt):
    marketing = state["supervisor"]["results"].get("marketing", {})
    campaign = (marketing.get("output") or {}).get("campaign")
    result = await QualityAgent().run({"campaign": campaign}, context_from_state(state))
    return {"quality": result.output}


def after_quality(state) -> str:
    return "ok" if state["quality"]["passed"] else "blocked"


async def quality_blocked(state, rt):
    raise WorkflowAbort(
        "blocked",
        "Quality gate failed: "
        + "; ".join(
            i["message"]
            for i in state["quality"]["issues"]
            if i["severity"] == "critical"
        ),
    )


async def build_actions(state, rt):
    actions = list(state.get("proposed_actions", []))
    draft_index = next(
        (i for i, a in enumerate(actions) if a["tool"] == "create_campaign_draft"), None
    )
    if draft_index is not None:
        campaign = actions[draft_index]["arguments"]
        actions.append(
            {
                "tool": "publish_campaign",
                "agent": "marketing",
                "rationale": "Publishing spends budget — requires owner approval",
                "arguments": {
                    "campaign_id": f"$ref:{draft_index}.result.campaign_id",
                    "budget": campaign.get("budget", 0),
                    "discount_percent": campaign.get("discount_percent", 0),
                },
                "skip_if_missing_ref": True,
            }
        )
        if "email" in campaign.get("channels", []):
            from sqlalchemy import select

            rows = (
                await rt.db.execute(
                    select(Customer.email)
                    .where(
                        Customer.workspace_id == rt.workspace_id,
                        Customer.email.is_not(None),
                    )
                    .limit(500)
                )
            ).all()
            recipients = sorted({r[0] for r in rows if r[0]})
            if recipients:
                actions.append(
                    {
                        "tool": "send_bulk_email",
                        "agent": "marketing",
                        "rationale": f"Email {len(recipients)} existing customers about the campaign",
                        "arguments": {
                            "recipients": recipients,
                            "subject": f"New from {context_from_state(state).business_name}",
                            "body": campaign.get("content", {}).get("email", "")[:20000]
                            or "New offer!",
                            "campaign_id": f"$ref:{draft_index}.result.campaign_id",
                        },
                        "skip_if_missing_ref": True,
                    }
                )
    return {"actions": actions}


async def run_actions(state, rt):
    return await execute_actions(state, rt)


async def calculate_kpis(state, rt):
    report = await AnalyticsService(rt.db, rt.workspace_id).report(persist=True)
    return {"kpis": report["kpis"], "anomalies": report["anomalies"]}


async def generate_report(state, rt):
    results = state.get("actions_results", [])
    executed = [r for r in results if r["status"] in ("executed", "deduplicated")]
    campaign_id = next(
        (
            r["result"]["campaign_id"]
            for r in executed
            if r["tool"] == "create_campaign_draft" and r.get("result")
        ),
        None,
    )
    published = any(
        r["tool"] == "publish_campaign" and r["status"] == "executed" for r in results
    )
    marketing = state["supervisor"]["results"].get("marketing", {}).get("output", {})
    summary = (
        f"Campaign {'published' if published else 'drafted'} for "
        f"{marketing.get('positioning', 'the selected products')} across "
        f"{', '.join(marketing.get('channels', []))} with budget "
        f"{state['plan']['slots'].get('budget', 0):,.0f}."
    )
    await rt.memory.write(
        "campaign_history",
        f"campaign:{campaign_id or rt.run_id}",
        summary,
        SourceType.WORKFLOW,
        created_by="sell_products",
        source_id=str(campaign_id),
        workflow_run_id=rt.run_id,
        commit=True,
    )
    return {
        "report": {
            "summary": summary,
            "campaign_id": campaign_id,
            "published": published,
            "actions": [{"tool": r["tool"], "status": r["status"]} for r in results],
            "conflicts_resolved": state["supervisor"].get("resolutions", []),
            "quality": state.get("quality", {}),
            "kpis": state.get("kpis", {}),
        }
    }


@register_workflow(
    "sell_products",
    "1.0",
    "Goal -> plan -> parallel specialists -> approval-gated campaign",
    {"goal": "str", "answers": "dict (optional)", "plan": "dict (optional, from goal)"},
)
def build_graph() -> StateGraph:
    g = StateGraph("sell_products", "1.0", "Sell products campaign workflow")
    g.add_node("load_context", load_context_node, RetryPolicy(max_attempts=3))
    g.add_node("parse_goal", parse_goal)
    g.add_node("ask_clarification", ask_clarification)
    g.add_node("risk_assessment", risk_assessment)
    g.add_node("supervisor", supervisor, RetryPolicy(max_attempts=2))
    g.add_node("quality_check", quality_check)
    g.add_node("quality_blocked", quality_blocked)
    g.add_node("build_actions", build_actions)
    g.add_node("execute_actions", run_actions)
    g.add_node("calculate_kpis", calculate_kpis)
    g.add_node("generate_report", generate_report)
    g.set_entry_point("load_context")
    g.add_edge("load_context", "parse_goal")
    g.add_conditional_edges(
        "parse_goal",
        lambda s: "clarify" if s.get("needs_clarification") else "ok",
        {"clarify": "ask_clarification", "ok": "risk_assessment"},
    )
    g.add_edge("ask_clarification", "parse_goal")
    g.add_edge("risk_assessment", "supervisor")
    g.add_edge("supervisor", "quality_check")
    g.add_conditional_edges(
        "quality_check",
        after_quality,
        {"ok": "build_actions", "blocked": "quality_blocked"},
    )
    g.add_edge("quality_blocked", END)
    g.add_edge("build_actions", "execute_actions")
    g.add_edge("execute_actions", "calculate_kpis")
    g.add_edge("calculate_kpis", "generate_report")
    g.add_edge("generate_report", END)
    return g
