"""Business Data MCP server entrypoint (stdio). HTTP: POST /mcp/business-data."""

import asyncio

from app.mcp.stdio import serve

if __name__ == "__main__":
    asyncio.run(serve("business_data"))
