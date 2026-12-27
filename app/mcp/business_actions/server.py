"""Business Actions MCP server entrypoint (stdio). HTTP: POST /mcp/business-actions."""

import asyncio

from app.mcp.stdio import serve

if __name__ == "__main__":
    asyncio.run(serve("business_actions"))
