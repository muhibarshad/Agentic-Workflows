"""
Minimal, spec-shaped MCP server core (JSON-RPC 2.0) — no SDK dependency.

Implements the tool subset of the Model Context Protocol:
  initialize, notifications/initialized, ping, tools/list, tools/call
Used by both the HTTP transport (``app/routers/mcp.py``) and the stdio
transport (``python -m app.mcp.business_data.server``).

Every tools/call goes through the governed ``ToolExecutor``, so MCP clients
get the same permissions, policy checks, approvals, idempotency and audit
as in-process agents.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import AppException
from app.tools.executor import ToolExecutor
from app.tools.registry import tools_for_server

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = (
    -32700,
    -32600,
    -32601,
    -32602,
    -32603,
)

SERVERS = {
    "business_data": {
        "title": "AetherOS Business Data",
        "instructions": "Read-only access to the business profile, catalog, inventory, "
        "segments, leads, knowledge base and KPIs.",
    },
    "business_actions": {
        "title": "AetherOS Business Actions",
        "instructions": "Write and side-effect tools. Risky actions return "
        "approval_required until a human approves them.",
    },
}


@dataclass
class MCPPrincipal:
    workspace_id: UUID
    principal: str  # "user" | agent name | "apikey:<id>"
    scopes: list[str] | None = None
    trusted: bool = True
    meta: dict = field(default_factory=dict)


def _ok(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id, code: int, message: str, data=None) -> dict:
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": error}


class MCPServer:
    def __init__(self, server: str):
        if server not in SERVERS:
            raise ValueError(f"Unknown MCP server '{server}'")
        self.server = server

    def tools(self):
        return tools_for_server(self.server)

    async def handle(
        self, message: dict | list, db: AsyncSession, principal: MCPPrincipal
    ):
        if isinstance(message, list):  # JSON-RPC batch
            responses = [await self.handle(m, db, principal) for m in message]
            return [r for r in responses if r is not None]
        if (
            not isinstance(message, dict)
            or message.get("jsonrpc") != "2.0"
            or "method" not in message
        ):
            return _err(
                message.get("id") if isinstance(message, dict) else None,
                INVALID_REQUEST,
                "Invalid JSON-RPC request",
            )
        method = message["method"]
        req_id = message.get("id")
        params = message.get("params") or {}
        is_notification = "id" not in message

        if method == "initialize":
            result = {
                "protocolVersion": settings.mcp_protocol_version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": f"aetheros-{self.server.replace('_', '-')}",
                    "title": SERVERS[self.server]["title"],
                    "version": "1.0.0",
                },
                "instructions": SERVERS[self.server]["instructions"],
            }
            return _ok(req_id, result)
        if method.startswith("notifications/"):
            return None
        if method == "ping":
            return _ok(req_id, {})
        if method == "tools/list":
            return _ok(req_id, {"tools": [t.mcp_descriptor() for t in self.tools()]})
        if method == "tools/call":
            return await self._call(req_id, params, db, principal)
        if is_notification:
            return None
        return _err(req_id, METHOD_NOT_FOUND, f"Method not found: {method}")

    async def _call(
        self, req_id, params: dict, db: AsyncSession, principal: MCPPrincipal
    ) -> dict:
        name = params.get("name")
        if name not in {t.name for t in self.tools()}:
            return _err(
                req_id,
                INVALID_PARAMS,
                f"Unknown tool '{name}' on server '{self.server}'",
            )
        arguments = params.get("arguments") or {}
        meta = params.get("_meta") or {}
        executor = ToolExecutor(
            db,
            principal.workspace_id,
            trusted=principal.trusted,
            scopes=principal.scopes,
        )
        try:
            outcome = await executor.call(
                principal.principal,
                name,
                arguments,
                idempotency_key=meta.get("idempotency_key"),
                approval_id=meta.get("approval_id"),
            )
        except AppException as exc:
            return _ok(
                req_id,
                {"content": [{"type": "text", "text": exc.message}], "isError": True},
            )
        payload = outcome.to_dict()
        return _ok(
            req_id,
            {
                "content": [{"type": "text", "text": json.dumps(payload, default=str)}],
                "structuredContent": payload,
                "isError": not outcome.ok,
            },
        )
