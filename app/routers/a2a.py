"""
A2A endpoints (Phase 12):
  GET  /.well-known/agent-card.json   public agent card
  POST /a2a                           JSON-RPC: message/send, tasks/get, tasks/cancel (X-API-Key, scope 'a2a')
  /api/a2a/agents                     register / list / test / remove external agents
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, HttpUrl

from app.a2a.adapter import A2AClient, A2AError
from app.a2a.agent_card import CardValidationError, build_agent_card
from app.a2a.schemas import Message
from app.a2a.task_manager import task_manager
from app.core.exceptions import (
    AuthError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.memory.crypto import encrypt
from app.repositories.domain import ExternalAgentRepository
from app.services.audit_service import AuditService
from app.services.security_service import authenticate_api_key

router = APIRouter(tags=["A2A"])


@router.get("/.well-known/agent-card.json")
async def agent_card():
    return build_agent_card()


def _rpc_error(req_id, code, message):
    return JSONResponse(
        {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}
    )


@router.post("/a2a")
async def a2a_rpc(request: Request, db: DbSession):
    key = await authenticate_api_key(db, request.headers.get("x-api-key", ""))
    if "a2a" not in key.scopes:
        raise PermissionDeniedError("API key lacks the 'a2a' scope")
    try:
        body = await request.json()
    except ValueError:
        return _rpc_error(None, -32700, "Parse error")
    req_id, method, params = (
        body.get("id"),
        body.get("method"),
        body.get("params") or {},
    )
    if method == "message/send":
        try:
            message = Message.model_validate(params.get("message"))
        except Exception:
            return _rpc_error(req_id, -32602, "Invalid message")
        task = await task_manager.send(message, db, key.workspace_id)
        await AuditService(db, key.workspace_id).record(
            "a2a.task",
            actor_type="agent",
            actor_id=f"apikey:{key.id}",
            resource_type="a2a_task",
            resource_id=task.id,
            payload={
                "skill": task.metadata.get("skill"),
                "state": task.status.state.value,
            },
        )
        return {"jsonrpc": "2.0", "id": req_id, "result": task.model_dump(mode="json")}
    if method in ("tasks/get", "tasks/cancel"):
        task = (task_manager.get if method == "tasks/get" else task_manager.cancel)(
            params.get("id", "")
        )
        if task is None:
            return _rpc_error(req_id, -32001, "Task not found")
        return {"jsonrpc": "2.0", "id": req_id, "result": task.model_dump(mode="json")}
    return _rpc_error(req_id, -32601, f"Method not found: {method}")


class ExternalAgentRegister(BaseModel):
    base_url: HttpUrl
    api_key: str | None = Field(None, max_length=500)
    trusted: bool = False


def _agent_out(a) -> dict:
    return {
        "id": a.id,
        "name": a.name,
        "base_url": a.base_url,
        "skills": a.skills,
        "trusted": a.trusted,
        "enabled": a.enabled,
        "card": a.card,
        "created_at": a.created_at,
    }


@router.post("/api/a2a/agents", status_code=status.HTTP_201_CREATED)
async def register_agent(data: ExternalAgentRegister, ctx: AdminCtx, db: DbSession):
    client = A2AClient(str(data.base_url), data.api_key)
    try:
        card = await client.fetch_card()
    except CardValidationError as exc:
        raise ValidationError(str(exc)) from exc
    except A2AError as exc:
        raise ValidationError(str(exc)) from exc
    agent = await ExternalAgentRepository(db, ctx.workspace_id).create(
        name=card["name"],
        base_url=str(data.base_url).rstrip("/"),
        card=card,
        skills=[s["id"] for s in card["skills"]],
        api_key_encrypted=encrypt(data.api_key) if data.api_key else None,
        trusted=data.trusted,
        enabled=True,
    )
    await AuditService(db, ctx.workspace_id).record(
        "a2a.agent_registered",
        actor_type="user",
        actor_id=str(ctx.user.id),
        resource_type="external_agent",
        resource_id=str(agent.id),
        payload={"name": agent.name},
    )
    return _agent_out(agent)


@router.get("/api/a2a/agents")
async def list_agents(ctx: WorkspaceCtx, db: DbSession):
    return [
        _agent_out(a)
        for a in await ExternalAgentRepository(db, ctx.workspace_id).list(limit=100)
    ]


@router.post("/api/a2a/agents/{agent_id}/test")
async def test_agent(agent_id: UUID, ctx: AdminCtx, db: DbSession):
    agent = await ExternalAgentRepository(db, ctx.workspace_id).get(agent_id)
    if agent is None:
        raise NotFoundError("External agent not found")
    client = A2AClient.from_registry_entry(
        {"base_url": agent.base_url, "api_key_encrypted": agent.api_key_encrypted}
    )
    try:
        result = await client.run_skill(agent.skills[0], {"ping": True})
        return {"ok": True, "skill": agent.skills[0], "result": result}
    except A2AError as exc:
        return {"ok": False, "error": str(exc)}


@router.delete("/api/a2a/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(agent_id: UUID, ctx: AdminCtx, db: DbSession):
    repo = ExternalAgentRepository(db, ctx.workspace_id)
    agent = await repo.get(agent_id)
    if agent is None:
        raise NotFoundError("External agent not found")
    await repo.delete(agent)


__all__ = ["router", "AuthError"]
