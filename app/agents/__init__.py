"""
Agent registry + factory (Phase 3).

``AGENT_REGISTRY`` is the single source of truth for which agents exist,
what they do and which tools they may use (``allowed_tools`` feeds the tool
permission matrix).
"""

from __future__ import annotations

from app.agents.analytics_agent import AnalyticsAgent
from app.agents.base import AgentContext, AgentResult, BaseAgent, ProposedAction
from app.agents.inventory_agent import InventoryAgent
from app.agents.marketing_agent import MarketingAgent
from app.agents.onboarding_agent import OnboardingAgent
from app.agents.planner_agent import PlannerAgent
from app.agents.quality_agent import QualityAgent
from app.agents.sales_agent import SalesAgent
from app.agents.supervisor_agent import SupervisorAgent
from app.agents.support_agent import SupportAgent

AGENT_REGISTRY: dict[str, type[BaseAgent]] = {
    cls.name: cls
    for cls in (
        OnboardingAgent,
        PlannerAgent,
        SupervisorAgent,
        MarketingAgent,
        SalesAgent,
        SupportAgent,
        InventoryAgent,
        AnalyticsAgent,
        QualityAgent,
    )
}


def get_agent(name: str) -> BaseAgent:
    if name not in AGENT_REGISTRY:
        raise KeyError(f"Unknown agent '{name}'")
    return AGENT_REGISTRY[name]()


__all__ = [
    "AGENT_REGISTRY",
    "AgentContext",
    "AgentResult",
    "BaseAgent",
    "ProposedAction",
    "get_agent",
]
