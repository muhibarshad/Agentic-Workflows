"""
Tool permission matrix — least privilege per agent (Phase 6/11).

Derived from each agent's ``allowed_tools`` so the agent class is the single
source of truth. Humans (via the API or an MCP client) are principals too:
``user`` may call everything (policy + approvals still apply), API-key
callers are limited by key scopes.
"""

from __future__ import annotations

from app.core.exceptions import PermissionDeniedError
from app.tools.registry import ToolCategory, get_tool

HUMAN_PRINCIPALS = {"user"}

SCOPE_TO_CATEGORIES = {
    "tools:read": {ToolCategory.READ_ONLY},
    "tools:write": {ToolCategory.READ_ONLY, ToolCategory.WRITE_REVIEW},
    "tools:execute": {
        ToolCategory.READ_ONLY,
        ToolCategory.WRITE_REVIEW,
        ToolCategory.EXTERNAL_SIDE_EFFECT,
    },
}


def agent_permissions() -> dict[str, frozenset[str]]:
    from app.agents import AGENT_REGISTRY

    return {name: cls.allowed_tools for name, cls in AGENT_REGISTRY.items()}


def is_allowed(principal: str, tool_name: str, scopes: list[str] | None = None) -> bool:
    spec = get_tool(tool_name)
    if spec is None:
        return False
    if principal in HUMAN_PRINCIPALS:
        return True
    if principal.startswith("apikey:"):
        allowed: set = set()
        for scope in scopes or []:
            allowed |= SCOPE_TO_CATEGORIES.get(scope, set())
        return spec.category in allowed
    return tool_name in agent_permissions().get(principal, frozenset())


def check_permission(
    principal: str, tool_name: str, scopes: list[str] | None = None
) -> None:
    if not is_allowed(principal, tool_name, scopes):
        raise PermissionDeniedError(
            f"'{principal}' is not permitted to call tool '{tool_name}'"
        )
