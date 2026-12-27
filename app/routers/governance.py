"""Audit trail, policy decisions, tool registry and agent registry APIs."""

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.agents import AGENT_REGISTRY
from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.policies.approval_matrix import APPROVAL_MATRIX
from app.policies.engine import policy_engine
from app.repositories.domain import (
    AgentConfigRepository,
    PolicyDecisionRepository,
    ToolCallRepository,
)
from app.services.audit_service import AuditService
from app.services.policy_service import PolicyService
from app.tools.registry import load_tools

router = APIRouter(prefix="/api/governance", tags=["Governance"])


@router.get("/audit")
async def audit_events(
    ctx: AdminCtx,
    db: DbSession,
    event_type: str | None = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
):
    events = await AuditService(db, ctx.workspace_id).list(limit, offset, event_type)
    return [
        {
            "sequence": e.sequence,
            "event_type": e.event_type,
            "actor_type": e.actor_type,
            "actor_id": e.actor_id,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "payload": e.payload,
            "hash": e.hash,
            "created_at": e.created_at,
        }
        for e in events
    ]


@router.get("/audit/verify", summary="Verify the tamper-evident audit hash chain")
async def verify_audit(ctx: AdminCtx, db: DbSession):
    return await AuditService(db, ctx.workspace_id).verify_chain()


@router.get("/policy-decisions")
async def policy_decisions(
    ctx: AdminCtx, db: DbSession, limit: int = Query(100, le=500)
):
    rows = await PolicyDecisionRepository(db, ctx.workspace_id).list(limit=limit)
    return [
        {
            "id": r.id,
            "action": r.action,
            "agent": r.agent_name,
            "decision": r.decision,
            "risk_level": r.risk_level,
            "reasons": r.reasons,
            "violated_rules": r.violated_rules,
            "created_at": r.created_at,
        }
        for r in rows
    ]


class PolicyCheck(BaseModel):
    action: str
    arguments: dict = {}
    agent: str | None = None


@router.post("/policy/evaluate", summary="Dry-run the policy engine (no side effects)")
async def evaluate_policy(data: PolicyCheck, ctx: WorkspaceCtx, db: DbSession):
    policies = await PolicyService(db, ctx.workspace_id).policies()
    return policy_engine.evaluate(
        data.action, data.arguments, policies, agent=data.agent
    ).to_dict()


@router.get("/approval-matrix")
async def approval_matrix(ctx: WorkspaceCtx):
    return [
        {
            "action": r.action,
            "risk": r.risk.value,
            "approval": r.approval.value,
            "policy_flag": r.policy_flag,
            "description": r.description,
        }
        for r in APPROVAL_MATRIX.values()
    ]


@router.get("/tools")
async def tools(ctx: WorkspaceCtx):
    return [t.mcp_descriptor() | {"server": t.server} for t in load_tools().values()]


@router.get("/tool-calls")
async def tool_calls(ctx: AdminCtx, db: DbSession, limit: int = Query(100, le=500)):
    rows = await ToolCallRepository(db, ctx.workspace_id).list(limit=limit)
    return [
        {
            "id": r.id,
            "tool": r.tool_name,
            "agent": r.agent_name,
            "status": r.status,
            "category": r.category,
            "latency_ms": r.latency_ms,
            "error": r.error,
            "workflow_run_id": r.workflow_run_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/agents")
async def agents(ctx: WorkspaceCtx, db: DbSession):
    configs = {
        c.agent_name: c
        for c in await AgentConfigRepository(db, ctx.workspace_id).list(limit=100)
    }
    out = []
    for name, cls in AGENT_REGISTRY.items():
        info = cls().describe()
        cfg = configs.get(name)
        info["enabled"] = cfg.enabled if cfg else True
        info["config"] = cfg.config if cfg else {}
        out.append(info)
    return out


class AgentConfigUpdate(BaseModel):
    enabled: bool | None = None
    config: dict | None = None


@router.patch("/agents/{name}")
async def update_agent(
    name: str, data: AgentConfigUpdate, ctx: AdminCtx, db: DbSession
):
    from app.core.exceptions import NotFoundError

    if name not in AGENT_REGISTRY:
        raise NotFoundError(f"Unknown agent '{name}'")
    repo = AgentConfigRepository(db, ctx.workspace_id)
    cfg = await repo.get_by(agent_name=name)
    fields = data.model_dump(exclude_none=True)
    if cfg is None:
        cfg = await repo.create(
            agent_name=name,
            version=AGENT_REGISTRY[name].version,
            enabled=fields.get("enabled", True),
            config=fields.get("config", {}),
        )
    else:
        cfg = await repo.update(cfg, **fields)
    return {"agent_name": cfg.agent_name, "enabled": cfg.enabled, "config": cfg.config}
