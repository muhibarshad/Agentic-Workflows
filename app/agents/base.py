"""
Abstract agent contract (Phase 3).

Design rule — AGENT STATE ISOLATION:
  Agents are pure reasoning units. They receive an immutable ``AgentContext``
  snapshot (assembled once per run by ``ContextAssembler``) and return an
  ``AgentResult`` containing their output plus *proposed* tool calls.
  Agents never touch the DB session; the workflow executes proposed
  actions sequentially through ``ToolExecutor`` (permissions -> validation
  -> policy -> approval -> idempotency -> audit). This makes parallel agent
  execution safe and every side effect governable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any

from app.llm.structured import ReasoningEngine, Usage, get_reasoning_engine


@dataclass(frozen=True)
class AgentContext:
    workspace_id: str
    business: dict = field(default_factory=dict)
    policies: dict = field(default_factory=dict)
    products: list[dict] = field(default_factory=list)
    segments: list[dict] = field(default_factory=list)
    knowledge: list[dict] = field(default_factory=list)
    memories: list[dict] = field(default_factory=list)
    external_agents: list[dict] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AgentContext":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in (data or {}).items() if k in known})

    @property
    def currency(self) -> str:
        return self.business.get("currency") or "USD"

    @property
    def business_name(self) -> str:
        return self.business.get("business_name") or "our business"


@dataclass
class ProposedAction:
    tool: str
    arguments: dict
    agent: str
    rationale: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgentResult:
    agent: str
    success: bool = True
    output: dict = field(default_factory=dict)
    actions: list[ProposedAction] = field(default_factory=list)
    confidence: float = 1.0
    notes: list[str] = field(default_factory=list)
    error: str | None = None
    usage: list[Usage] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "agent": self.agent,
            "success": self.success,
            "output": self.output,
            "actions": [a.to_dict() for a in self.actions],
            "confidence": self.confidence,
            "notes": self.notes,
            "error": self.error,
            "usage": [asdict(u) for u in self.usage],
        }


class BaseAgent(ABC):
    name: str = "base"
    description: str = ""
    version: str = "1.0"
    department: str = "core"
    allowed_tools: frozenset[str] = frozenset()
    trusted: bool = True

    def __init__(self, engine: ReasoningEngine | None = None):
        self.engine = engine or get_reasoning_engine()

    @abstractmethod
    async def run(self, task: dict[str, Any], context: AgentContext) -> AgentResult: ...

    def propose(
        self, tool: str, arguments: dict, rationale: str = ""
    ) -> ProposedAction:
        if tool not in self.allowed_tools:
            raise PermissionError(f"Agent '{self.name}' may not propose tool '{tool}'")
        return ProposedAction(
            tool=tool, arguments=arguments, agent=self.name, rationale=rationale
        )

    def describe(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "department": self.department,
            "allowed_tools": sorted(self.allowed_tools),
            "trusted": self.trusted,
        }
