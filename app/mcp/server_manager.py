"""MCP server lifecycle + health (Phase 6). Servers are in-process; the
manager exposes status/health and a reconnect hook for future remote ones."""

from __future__ import annotations

import time

from app.mcp.protocol import SERVERS, MCPServer

_started_at = time.time()


class MCPServerManager:
    def __init__(self):
        self.servers = {name: MCPServer(name) for name in SERVERS}

    def get(self, name: str) -> MCPServer:
        return self.servers[name]

    def health(self) -> list[dict]:
        out = []
        for name, server in self.servers.items():
            tools = server.tools()
            out.append(
                {
                    "name": name,
                    "title": SERVERS[name]["title"],
                    "status": "up" if tools else "degraded",
                    "transport": ["streamable-http", "stdio"],
                    "endpoint": f"/mcp/{name.replace('_', '-')}",
                    "tools": len(tools),
                    "uptime_seconds": round(time.time() - _started_at, 1),
                }
            )
        return out

    def restart(self, name: str) -> dict:
        self.servers[name] = MCPServer(name)
        return {"name": name, "status": "restarted"}


server_manager = MCPServerManager()
