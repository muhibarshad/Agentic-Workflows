"""Launch-business workflow: onboarding review -> blueprint -> enable agents."""

from __future__ import annotations

from app.agents import AGENT_REGISTRY
from app.repositories.domain import AgentConfigRepository
from app.services.onboarding_service import OnboardingService
from app.workflows.base import register_workflow
from app.workflows.engine import END, StateGraph


async def blueprint(state, rt):
    service = OnboardingService(
        rt.db, rt.workspace_id, actor_id="workflow:launch_business"
    )
    status = await service.status()
    bp = await service.generate_blueprint()
    return {"onboarding": status.model_dump(), "blueprint": bp}


async def enable_agents(state, rt):
    repo = AgentConfigRepository(rt.db, rt.workspace_id)
    enabled = []
    for name in state["blueprint"]["recommended_agents"]:
        if name not in AGENT_REGISTRY:
            continue
        existing = await repo.get_by(agent_name=name)
        if existing is None:
            await repo.create(
                commit=False,
                agent_name=name,
                enabled=True,
                version=AGENT_REGISTRY[name].version,
                config={},
            )
        enabled.append(name)
    await rt.db.commit()
    return {
        "report": {
            "enabled_agents": enabled,
            "recommended_workflows": state["blueprint"]["recommended_workflows"],
            "readiness_score": state["blueprint"]["readiness_score"],
            "missing_information": state["blueprint"]["missing_information"],
        }
    }


@register_workflow(
    "launch_business", "1.0", "Review onboarding, generate blueprint, enable agents"
)
def build_graph() -> StateGraph:
    g = StateGraph("launch_business", "1.0", "Launch business")
    g.add_node("blueprint", blueprint)
    g.add_node("enable_agents", enable_agents)
    g.set_entry_point("blueprint")
    g.add_edge("blueprint", "enable_agents")
    g.add_edge("enable_agents", END)
    return g
