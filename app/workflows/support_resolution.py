"""
Support resolution workflow (Phase 9):
classify -> retrieve -> draft -> quality -> review
   low risk    -> auto_send
   medium risk -> human review (approval gate on sending)
   high risk   -> escalate (refund / complaint / legal ALWAYS escalate)
-> learn -> END
"""

from __future__ import annotations

from uuid import UUID

from app.agents.quality_agent import QualityAgent
from app.agents.support_agent import SupportAgent
from app.core.exceptions import NotFoundError
from app.memory.provenance import SourceType
from app.models.conversation import TicketStatus
from app.repositories.domain import SupportTicketRepository
from app.services.audit_service import AuditService
from app.services.knowledge_service import KnowledgeService
from app.workflows.base import context_from_state, execute_actions, register_workflow
from app.workflows.common import load_context_node, record_usage
from app.workflows.engine import END, RetryPolicy, StateGraph


async def load_ticket(state, rt):
    inp = state.get("input", {})
    repo = SupportTicketRepository(rt.db, rt.workspace_id)
    ticket = await repo.get(UUID(str(inp["ticket_id"])))
    if ticket is None:
        raise NotFoundError("Ticket not found")
    return {
        "ticket": {
            "id": str(ticket.id),
            "customer_name": ticket.customer_name,
            "customer_email": ticket.customer_email,
            "subject": ticket.subject,
            "message": ticket.message,
            "channel": ticket.channel,
        }
    }


async def retrieve(state, rt):
    t = state["ticket"]
    hits = await KnowledgeService(rt.db, rt.workspace_id).search(
        f"{t['subject']} {t['message']}", top_k=3
    )
    return {"knowledge": [h.model_dump(mode="json") for h in hits]}


async def classify_and_draft(state, rt):
    result = await SupportAgent().run(
        {"ticket": state["ticket"], "knowledge": state["knowledge"]},
        context_from_state(state),
    )
    await record_usage(rt, result)
    out = result.output
    repo = SupportTicketRepository(rt.db, rt.workspace_id)
    ticket = await repo.get(UUID(state["ticket"]["id"]))
    await repo.update(
        ticket,
        intent=out["intent"],
        intent_confidence=out["intent_confidence"],
        urgency=out["urgency"],
        risk_level=out["risk_level"],
        injection_flagged=out["injection_flagged"],
    )
    return {"support": out, "actions": [a.to_dict() for a in result.actions]}


async def quality(state, rt):
    result = await QualityAgent().run(
        {"reply": state["support"]["draft_reply"]}, context_from_state(state)
    )
    route = state["support"]["route"]
    if not result.output["passed"] or result.output["requires_human_review"]:
        route = "escalate" if not result.output["passed"] else "suggest_to_human"
    return {"quality": result.output, "route": route}


def review(state) -> str:
    return state["route"]


async def auto_send(state, rt):
    return await execute_actions(state, rt)


async def human_review(state, rt):
    actions = [a for a in state["actions"] if a["tool"] == "draft_customer_reply"]
    t = state["ticket"]
    if t.get("customer_email"):
        actions.append(
            {
                "tool": "send_email",
                "agent": "support",
                "require_approval": True,
                "rationale": "Medium-risk reply — human review before sending",
                "arguments": {
                    "to": t["customer_email"],
                    "subject": f"Re: {t['subject']}"[:255],
                    "body": state["support"]["draft_reply"],
                    "related_type": "ticket",
                    "related_id": t["id"],
                },
            }
        )
    state_update = {"actions": actions}
    if not state.get("actions_cursor") and not state.get("pending_approval"):
        repo = SupportTicketRepository(rt.db, rt.workspace_id)
        ticket = await repo.get(UUID(t["id"]))
        await repo.update(
            ticket,
            status=TicketStatus.PENDING_REVIEW.value,
            resolution_route="suggest_to_human",
        )
    merged = {**state, **state_update}
    return {**state_update, **await execute_actions(merged, rt)}


async def escalate(state, rt):
    actions = [a for a in state["actions"] if a["tool"] == "draft_customer_reply"]
    result = await execute_actions({**state, "actions": actions}, rt)
    repo = SupportTicketRepository(rt.db, rt.workspace_id)
    ticket = await repo.get(UUID(state["ticket"]["id"]))
    await repo.update(
        ticket, status=TicketStatus.ESCALATED.value, resolution_route="escalate"
    )
    await AuditService(rt.db, rt.workspace_id).record(
        "support.escalated",
        actor_type="agent",
        actor_id="support",
        resource_type="ticket",
        resource_id=state["ticket"]["id"],
        payload={
            "intent": state["support"]["intent"],
            "risk_level": state["support"]["risk_level"],
        },
    )
    return {**result, "actions": actions}


async def finalize(state, rt):
    repo = SupportTicketRepository(rt.db, rt.workspace_id)
    ticket = await repo.get(UUID(state["ticket"]["id"]))
    results = state.get("actions_results", [])
    sent = any(
        r["tool"] == "send_email" and r["status"] in ("executed", "deduplicated")
        for r in results
    )
    if state["route"] != "escalate":
        await repo.update(
            ticket,
            resolution_route=state["route"],
            status=(
                TicketStatus.RESOLVED.value
                if sent
                else TicketStatus.PENDING_REVIEW.value
            ),
            final_reply=state["support"]["draft_reply"] if sent else None,
        )
    s = state["support"]
    if s["grounded"] and state["route"] != "escalate":
        await rt.memory.write(
            "agent_experience",
            f"support_resolution:{s['intent']}",
            f"Intent '{s['intent']}' resolved via {state['route']} using: {', '.join(r for r in s['knowledge_refs'] if r)}",
            SourceType.AGENT_OUTPUT,
            created_by="support",
            source_id=state["ticket"]["id"],
            workflow_run_id=rt.run_id,
            commit=True,
        )
    return {
        "report": {
            "ticket_id": state["ticket"]["id"],
            "intent": s["intent"],
            "urgency": s["urgency"],
            "risk_level": s["risk_level"],
            "route": state["route"],
            "sent": sent,
            "quality": state["quality"],
            "actions": [{"tool": r["tool"], "status": r["status"]} for r in results],
        }
    }


@register_workflow(
    "support_resolution",
    "1.0",
    "Classify, ground, draft, review and send/escalate a ticket",
    {"ticket_id": "uuid"},
)
def build_graph() -> StateGraph:
    g = StateGraph("support_resolution", "1.0", "Support resolution")
    g.add_node("load_context", load_context_node, RetryPolicy(max_attempts=3))
    g.add_node("load_ticket", load_ticket)
    g.add_node("retrieve", retrieve)
    g.add_node("classify_and_draft", classify_and_draft)
    g.add_node("quality", quality)
    g.add_node("auto_send", auto_send)
    g.add_node("human_review", human_review)
    g.add_node("escalate", escalate)
    g.add_node("finalize", finalize)
    g.set_entry_point("load_context")
    g.add_edge("load_context", "load_ticket")
    g.add_edge("load_ticket", "retrieve")
    g.add_edge("retrieve", "classify_and_draft")
    g.add_edge("classify_and_draft", "quality")
    g.add_conditional_edges(
        "quality",
        review,
        {
            "auto_send": "auto_send",
            "suggest_to_human": "human_review",
            "escalate": "escalate",
        },
    )
    for n in ("auto_send", "human_review", "escalate"):
        g.add_edge(n, "finalize")
    g.add_edge("finalize", END)
    return g
