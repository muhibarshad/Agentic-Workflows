"""
stdio transport for MCP clients (Claude Desktop, IDEs):

    MCP_WORKSPACE_ID=<uuid> python -m app.mcp.business_data.server

Newline-delimited JSON-RPC on stdin/stdout. Runs as principal "user" for
the configured workspace (policy + approvals still apply).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from uuid import UUID

from app.mcp.protocol import PARSE_ERROR, MCPPrincipal, MCPServer, _err


async def serve(server_name: str) -> None:
    from app.database import AsyncSessionLocal

    workspace = os.environ.get("MCP_WORKSPACE_ID")
    if not workspace:
        print("MCP_WORKSPACE_ID is required", file=sys.stderr)
        sys.exit(2)
    server = MCPServer(server_name)
    principal = MCPPrincipal(workspace_id=UUID(workspace), principal="user")
    loop = asyncio.get_running_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = _err(None, PARSE_ERROR, "Parse error")
        else:
            async with AsyncSessionLocal() as db:
                response = await server.handle(message, db, principal)
        if response is not None:
            sys.stdout.write(json.dumps(response, default=str) + "\n")
            sys.stdout.flush()
