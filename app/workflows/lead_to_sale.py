"""
Lead-to-sale workflow (Phase 9):
capture -> enrich+qualify+score (BANT) -> route -> act (CRM update,
follow-up, email) -> learn -> END.   Score > 80 escalates to a human rep.
"""

from __future__ import annotations

from uuid import UUID

from app.agents.sales_agent import SalesAgent
from app.core.exceptions import NotFoundError
from app.memory.provenance import SourceType
from app.repositories.domain import LeadRepository
from app.tools.executor import make_idempotency_key
from app.workflows.base import context_from_state, execute_actions, register_workflow
from app.workflows.common import load_context_node, record_usage
from app.workflows.engine import END, RetryPolicy, StateGraph


def _lead_dict(lead) -> dict:
    return {
        "id": str(lead.id),
        "full_name": lead.full_name,
        "email": lead.email,
        "phone": lead.phone,
        "company": lead.company,
        "city": lead.city,
        "source": lead.source,
        "message": lead.message,
        "budget": float(lead.budget) if lead.budget is not None else None,
        "is_decision_maker": lead.is_decision_maker,
        "need": lead.need,
        "timeline_days": lead.timeline_days,
    }


async def capture(state, rt):
    inp = state.get("input", {})
    repo = LeadRepository(rt.db, rt.workspace_id)
    if inp.get("lead_id"):
        lead = await repo.get(UUID(str(inp["lead_id"])))
        if lead is None:
            raise NotFoundError("Lead not found")
        return {"lead": _lead_dict(lead), "lead_created": False}
    data = {k: v for k, v in (inp.get("lead") or {}).items() if v is not None}
    key = inp.get("idempotency_key") or make_idempotency_key(
        "capture", "sales", "create_lead", data
    )
    outcome = await rt.tools.call("sales", "create_lead", data, idempotency_key=key)
    if not outcome.ok:
        raise RuntimeError(f"Lead capture failed: {outcome.status} {outcome.error}")
    lead = await repo.get(UUID(outcome.result["lead_id"]))
    return {
        "lead": _lead_dict(lead),
        "lead_created": bool(outcome.result.get("created")),
    }


async def qualify(state, rt):
    result = await SalesAgent().qualify(state["lead"], context_from_state(state))
    await record_usage(rt, result)
    return {
        "qualification": result.output,
        "actions": [a.to_dict() for a in result.actions],
    }


def route(state) -> str:
    return "escalate" if state["qualification"]["escalate"] else "act"


async def escalate(state, rt):
    q = state["qualification"]
    lead = state["lead"]
    actions = list(state["actions"])
    actions.append(
        {
            "tool": "create_followup_task",
            "agent": "sales",
            "rationale": "High-value lead: human sales rep must call",
            "arguments": {
                "lead_id": lead["id"],
                "due_in_days": 0,
                "channel": "phone",
                "title": f"HUMAN REP: call {lead['full_name']} (score {q['score']})",
                "message": q["followup_message"],
            },
        }
    )
    return {"actions": actions, "escalated": True}


async def act(state, rt):
    return await execute_actions(state, rt)


async def learn(state, rt):
    q = state["qualification"]
    await rt.memory.write(
        "agent_experience",
        f"lead_pattern:{q['qualification']}",
        f"Lead from source '{state['lead'].get('source')}' scored {q['score']} ({q['qualification']}) "
        f"with breakdown {q['breakdown']}; routed to {q['route']}.",
        SourceType.AGENT_OUTPUT,
        created_by="sales",
        source_id=state["lead"]["id"],
        workflow_run_id=rt.run_id,
        commit=True,
    )
    return {
        "report": {
            "lead_id": state["lead"]["id"],
            "score": q["score"],
            "qualification": q["qualification"],
            "route": q["route"],
            "escalated": state.get("escalated", False),
            "actions": [
                {"tool": r["tool"], "status": r["status"]}
                for r in state.get("actions_results", [])
            ],
        }
    }


@register_workflow(
    "lead_to_sale",
    "1.0",
    "Capture, enrich, BANT-score, route and follow up a lead",
    {"lead": "dict (new lead) | lead_id: uuid"},
)
def build_graph() -> StateGraph:
    g = StateGraph("lead_to_sale", "1.0", "Lead to sale")
    g.add_node("load_context", load_context_node, RetryPolicy(max_attempts=3))
    g.add_node("capture", capture)
    g.add_node("qualify", qualify)
    g.add_node("escalate", escalate)
    g.add_node("act", act)
    g.add_node("learn", learn)
    g.set_entry_point("load_context")
    g.add_edge("load_context", "capture")
    g.add_edge("capture", "qualify")
    g.add_conditional_edges("qualify", route, {"escalate": "escalate", "act": "act"})
    g.add_edge("escalate", "act")
    g.add_edge("act", "learn")
    g.add_edge("learn", END)
    return g
