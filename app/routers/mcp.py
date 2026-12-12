"""
MCP HTTP transport + management APIs (Phase 6).

POST /mcp/business-data      JSON-RPC 2.0 (MCP streamable-http, JSON responses)
POST /mcp/business-actions
Auth: ``Authorization: Bearer <JWT>`` (principal = user, or the agent named in
``X-Agent-Name`` for least-privilege testing) OR ``X-API-Key: aos_...``
(principal = apikey:<id>, limited by key scopes, untrusted => sandboxed).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from app.core.exceptions import AuthError, NotFoundError
from app.core.security import decode_access_token
from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.mcp.protocol import PARSE_ERROR, MCPPrincipal, _err
from app.mcp.server_manager import server_manager
from app.repositories.user_repository import UserRepository
from app.services.security_service import authenticate_api_key

router = APIRouter(tags=["MCP"])


async def _principal(request: Request, db) -> MCPPrincipal:
    api_key = request.headers.get("x-api-key")
    if api_key:
        key = await authenticate_api_key(db, api_key)
        return MCPPrincipal(
            workspace_id=key.workspace_id,
            principal=f"apikey:{key.id}",
            scopes=key.scopes,
            trusted="tools:execute" in key.scopes,
        )
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise AuthError("Missing credentials")
    user = await UserRepository(db).get_by_id(decode_access_token(auth[7:]))
    if user is None or not user.is_active or user.workspace_id is None:
        raise AuthError("User has no active workspace")
    agent = request.headers.get("x-agent-name")
    return MCPPrincipal(workspace_id=user.workspace_id, principal=agent or "user")


@router.post("/mcp/{server}", summary="MCP JSON-RPC endpoint")
async def mcp_endpoint(server: str, request: Request, db: DbSession):
    name = server.replace("-", "_")
    if name not in server_manager.servers:
        raise NotFoundError(f"Unknown MCP server '{server}'")
    principal = await _principal(request, db)
    try:
        message = json.loads(await request.body())
    except json.JSONDecodeError:
        return JSONResponse(_err(None, PARSE_ERROR, "Parse error"))
    response = await server_manager.get(name).handle(message, db, principal)
    if response is None:
        return Response(status_code=202)
    return JSONResponse(
        response,
        headers={
            "MCP-Protocol-Version": request.headers.get(
                "mcp-protocol-version", "2025-06-18"
            )
        },
    )


@router.get("/api/mcp/servers", tags=["MCP"])
async def list_servers(ctx: WorkspaceCtx):
    return server_manager.health()


@router.post("/api/mcp/servers/{name}/restart", tags=["MCP"])
async def restart_server(name: str, ctx: AdminCtx):
    if name not in server_manager.servers:
        raise NotFoundError(f"Unknown MCP server '{name}'")
    return server_manager.restart(name)
