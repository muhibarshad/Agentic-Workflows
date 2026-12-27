"""
Base workflow plumbing (Phase 3): DB checkpointer, workflow registry and the
shared governed ``execute_actions`` node helper.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentContext
from app.repositories.domain import WorkflowCheckpointRepository
from app.workflows.engine import Checkpoint, Interrupt, NodeRuntime, StateGraph


class DBCheckpointer:
    """Persists checkpoints in ``workflow_checkpoints`` (one row per node)."""

    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.repo = WorkflowCheckpointRepository(db, workspace_id)

    async def save(self, run_id, sequence, node, next_node, status, state):
        await self.repo.create(
            commit=True,
            run_id=run_id,
            sequence=sequence,
            node=node,
            next_node=next_node,
            status=status,
            state=state,
        )

    async def latest(self, run_id) -> Checkpoint | None:
        cp = await self.repo.latest(run_id)
        if cp is None:
            return None
        return Checkpoint(cp.sequence, cp.node, cp.next_node, cp.status, cp.state)


@dataclass
class WorkflowDefinition:
    name: str
    version: str
    description: str
    builder: Callable[[], StateGraph]
    input_schema: dict

    def graph(self) -> StateGraph:
        return self.builder()


WORKFLOW_REGISTRY: dict[str, WorkflowDefinition] = {}


def register_workflow(
    name: str, version: str, description: str, input_schema: dict | None = None
):
    def decorator(builder: Callable[[], StateGraph]):
        WORKFLOW_REGISTRY[name] = WorkflowDefinition(
            name, version, description, builder, input_schema or {}
        )
        return builder

    return decorator


def load_workflows() -> dict[str, WorkflowDefinition]:
    import app.workflows.executive_report  # noqa: F401
    import app.workflows.launch_business  # noqa: F401
    import app.workflows.lead_to_sale  # noqa: F401
    import app.workflows.sell_products  # noqa: F401
    import app.workflows.support_resolution  # noqa: F401

    return WORKFLOW_REGISTRY


def context_from_state(state: dict) -> AgentContext:
    return AgentContext.from_dict(state.get("context", {}))


_REF = re.compile(r"^\$ref:(\d+)\.(.+)$")


def _resolve_refs(value: Any, results: list[dict]) -> Any:
    """'$ref:<action_index>.result.campaign_id' -> value from an earlier action's outcome."""
    if isinstance(value, str):
        m = _REF.match(value)
        if not m:
            return value
        cur: Any = results[int(m.group(1))]
        for part in m.group(2).split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        return cur
    if isinstance(value, dict):
        return {k: _resolve_refs(v, results) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_refs(v, results) for v in value]
    return value


async def execute_actions(state: dict, rt: NodeRuntime, key: str = "actions") -> dict:
    """Execute proposed actions sequentially through the governed ToolExecutor.

    Pauses (Interrupt 'approval') whenever a tool needs human approval and
    continues from the same action when the run is resumed with the decision.
    """
    actions: list[dict] = state.get(key, [])
    results: list[dict] = list(state.get(f"{key}_results", []))
    cursor: int = int(state.get(f"{key}_cursor", 0))
    pending: dict | None = state.get("pending_approval")
    resume = rt.resume

    while cursor < len(actions):
        action = actions[cursor]
        approval_id = None
        if pending and pending.get("index") == cursor:
            decision = (
                (resume or {}).get("status") if isinstance(resume, dict) else None
            )
            if decision is None:
                raise Interrupt(
                    "approval",
                    {"approval_id": pending["approval_id"], "tool": pending["tool"]},
                    {
                        f"{key}_results": results,
                        f"{key}_cursor": cursor,
                        "pending_approval": pending,
                    },
                )
            if decision != "approved":
                results.append(
                    {
                        "tool": action["tool"],
                        "status": f"{decision}_by_human",
                        "approval_id": pending["approval_id"],
                        "result": None,
                        "arguments": action.get("arguments", {}),
                    }
                )
                cursor += 1
                pending, resume = None, None
                continue
            approval_id = pending["approval_id"]
        if action.get("skip_if_missing_ref"):
            resolved = _resolve_refs(action.get("arguments", {}), results)
            if any(v is None for v in resolved.values()):
                results.append(
                    {
                        "tool": action["tool"],
                        "status": "skipped",
                        "error": "dependency produced no value",
                        "result": None,
                        "arguments": {},
                    }
                )
                cursor += 1
                continue
        arguments = _resolve_refs(action.get("arguments", {}), results)
        outcome = await rt.tools.call(
            action["agent"],
            action["tool"],
            arguments,
            approval_id=approval_id,
            reason=action.get("rationale"),
            require_approval=action.get("require_approval", False),
        )
        if outcome.status == "approval_required":
            pending = {
                "approval_id": outcome.approval_id,
                "index": cursor,
                "tool": action["tool"],
                "risk_level": outcome.policy.get("risk_level"),
            }
            raise Interrupt(
                "approval",
                {
                    "approval_id": outcome.approval_id,
                    "tool": action["tool"],
                    "risk_level": outcome.policy.get("risk_level"),
                    "reasons": outcome.policy.get("reasons", []),
                },
                {
                    f"{key}_results": results,
                    f"{key}_cursor": cursor,
                    "pending_approval": pending,
                },
            )
        results.append(outcome.to_dict())
        cursor += 1
        pending, resume = None, None
        rt.resume = None
    return {
        f"{key}_results": results,
        f"{key}_cursor": cursor,
        "pending_approval": None,
    }
