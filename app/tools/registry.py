"""
Central tool catalog (Phase 6).

Tools are plain async Python handlers with a Pydantic input model. The same
registry backs (a) in-process agent tool calls via ``ToolExecutor`` and
(b) the two MCP servers (business_data / business_actions), so there is
exactly one implementation of every tool.
"""

from __future__ import annotations

import enum
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.policies.approval_matrix import get_rule
from app.policies.risk_classifier import RiskLevel


class ToolCategory(str, enum.Enum):
    READ_ONLY = "read_only"
    WRITE_REVIEW = "write_review"
    EXTERNAL_SIDE_EFFECT = "external_side_effect"


@dataclass
class ToolContext:
    db: AsyncSession
    workspace_id: UUID
    agent: str
    workflow_run_id: UUID | None = None
    integrations: dict = field(default_factory=dict)
    idempotency_key: str | None = None


Handler = Callable[[ToolContext, Any], Awaitable[dict]]


@dataclass
class ToolSpec:
    name: str
    description: str
    server: str
    category: ToolCategory
    input_model: type[BaseModel]
    handler: Handler

    @property
    def risk_level(self) -> RiskLevel:
        return get_rule(self.name).risk

    def mcp_descriptor(self) -> dict:
        schema = self.input_model.model_json_schema()
        return {
            "name": self.name,
            "title": self.name.replace("_", " ").title(),
            "description": self.description,
            "inputSchema": schema,
            "annotations": {
                "readOnlyHint": self.category == ToolCategory.READ_ONLY,
                "destructiveHint": self.category == ToolCategory.EXTERNAL_SIDE_EFFECT,
                "idempotentHint": True,
                "openWorldHint": self.category == ToolCategory.EXTERNAL_SIDE_EFFECT,
            },
            "_meta": {
                "risk_level": self.risk_level.value,
                "category": self.category.value,
            },
        }


TOOL_REGISTRY: dict[str, ToolSpec] = {}


def tool(
    name: str,
    description: str,
    server: str,
    category: ToolCategory,
    input_model: type[BaseModel],
):
    def decorator(fn: Handler) -> Handler:
        TOOL_REGISTRY[name] = ToolSpec(
            name, description, server, category, input_model, fn
        )
        return fn

    return decorator


_loaded = False


def load_tools() -> dict[str, ToolSpec]:
    global _loaded
    if not _loaded:
        import app.mcp.business_actions.tools  # noqa: F401
        import app.mcp.business_data.tools  # noqa: F401

        _loaded = True
    return TOOL_REGISTRY


def get_tool(name: str) -> ToolSpec | None:
    return load_tools().get(name)


def tools_for_server(server: str) -> list[ToolSpec]:
    return [t for t in load_tools().values() if t.server == server]
