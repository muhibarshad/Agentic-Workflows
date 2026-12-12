"""Nodes shared by several workflows."""

from __future__ import annotations

from app.agents.base import AgentResult
from app.workflows.engine import NodeRuntime


async def load_context_node(state: dict, rt: NodeRuntime) -> dict:
    query = (
        (state.get("input") or {}).get("goal")
        or (state.get("input") or {}).get("query")
        or ""
    )
    context, report = await rt.assembler.assemble(query=query)
    return {"context": context.to_dict(), "context_report": report}


async def record_usage(rt: NodeRuntime, result: AgentResult) -> float:
    total = 0.0
    for usage in result.usage:
        total += await rt.cost.record(result.agent, usage, rt.run_id)
    return total
