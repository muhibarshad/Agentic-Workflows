"""Tool-call audit logging — ledger row + hash-chained audit event."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.domain import ToolCallRepository
from app.services.audit_service import AuditService
from app.utils.hashing import to_jsonable
from app.utils.sanitizers import redact_obj


async def record_tool_call(
    db: AsyncSession,
    workspace_id: UUID,
    *,
    agent: str,
    tool_name: str,
    category: str,
    arguments: dict,
    status: str,
    idempotency_key: str,
    result: dict | None = None,
    error: str | None = None,
    approval_id: UUID | None = None,
    workflow_run_id: UUID | None = None,
    latency_ms: float = 0.0,
):
    call = await ToolCallRepository(db, workspace_id).create(
        commit=False,
        workflow_run_id=workflow_run_id,
        agent_name=agent,
        tool_name=tool_name,
        category=category,
        arguments=to_jsonable(redact_obj(arguments)),
        result=to_jsonable(result) if result is not None else None,
        status=status,
        error=error,
        idempotency_key=idempotency_key,
        approval_id=approval_id,
        latency_ms=round(latency_ms, 3),
    )
    await AuditService(db, workspace_id).record(
        f"tool.{status}",
        actor_type="agent" if agent != "user" else "user",
        actor_id=agent,
        resource_type="tool",
        resource_id=tool_name,
        payload={
            "arguments": arguments,
            "error": error,
            "workflow_run_id": str(workflow_run_id) if workflow_run_id else None,
        },
        commit=False,
    )
    return call
