"""Goal parsing, clarification, plan generation and execution (Phase 4)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.planner_agent import PlannerAgent
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    PolicyViolationError,
    ValidationError,
)
from app.memory.context_assembler import ContextAssembler
from app.models import Goal
from app.models.goal import GoalStatus
from app.observability.cost_tracker import CostTracker
from app.repositories.domain import GoalRepository
from app.services.audit_service import AuditService
from app.services.workflow_service import WorkflowService


class GoalService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = GoalRepository(db, workspace_id)
        self.planner = PlannerAgent()

    async def _plan(self, text: str, answers: dict | None = None) -> dict:
        context, _ = await ContextAssembler(self.db, self.workspace_id).assemble(
            query=text, include_knowledge=False, token_budget=1_000_000
        )
        result = await self.planner.run(
            {"goal": text, "answers": answers or {}}, context
        )
        if not result.success:
            raise PolicyViolationError(
                "Goal rejected: possible prompt injection detected"
            )
        for usage in result.usage:
            await CostTracker(self.db, self.workspace_id).record("planner", usage)
        return result.output

    def _apply(self, goal: Goal, output: dict) -> None:
        plan = output["plan"]
        goal.intent = output["intent"]
        goal.slots = output["slots"]
        goal.plan = plan
        goal.clarifying_questions = plan["clarifying_questions"]
        goal.risk_level = plan["risk_level"]
        goal.estimated_cost_usd = plan["estimated_cost"]["compute_usd"]
        goal.status = (
            GoalStatus.NEEDS_CLARIFICATION
            if output["needs_clarification"]
            else GoalStatus.PLANNED
        ).value

    async def submit(self, text: str, user_id: UUID) -> Goal:
        output = await self._plan(text)
        goal = Goal(
            workspace_id=self.workspace_id, user_id=user_id, natural_language=text
        )
        self._apply(goal, output)
        self.db.add(goal)
        await self.db.flush()
        await AuditService(self.db, self.workspace_id).record(
            "goal.submitted",
            actor_type="user",
            actor_id=str(user_id),
            resource_type="goal",
            resource_id=str(goal.id),
            payload={"intent": goal.intent, "risk": goal.risk_level},
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(goal)
        return goal

    async def get(self, goal_id: UUID) -> Goal:
        goal = await self.repo.get(goal_id)
        if goal is None:
            raise NotFoundError("Goal not found")
        return goal

    async def clarify(self, goal_id: UUID, answers: dict) -> Goal:
        goal = await self.get(goal_id)
        if goal.status not in (
            GoalStatus.NEEDS_CLARIFICATION.value,
            GoalStatus.PLANNED.value,
        ):
            raise ConflictError(f"Goal is {goal.status}")
        merged = {**(goal.slots or {}), **answers}
        output = await self._plan(goal.natural_language, merged)
        self._apply(goal, output)
        await self.db.commit()
        await self.db.refresh(goal)
        return goal

    async def execute(self, goal_id: UUID, user_id: UUID):
        goal = await self.get(goal_id)
        if goal.status != GoalStatus.PLANNED.value:
            raise ValidationError(
                f"Goal must be 'planned' to execute (is '{goal.status}')"
            )
        workflow = goal.plan.get("workflow")
        if not workflow:
            raise ValidationError("Plan has no executable workflow")
        input_data = {"goal": goal.natural_language, "plan": goal.plan}
        if workflow == "executive_report" and goal.intent == "inventory_check":
            input_data["focus"] = "inventory"
        goal.status = GoalStatus.EXECUTING.value
        await AuditService(self.db, self.workspace_id).record(
            "goal.approved_for_execution",
            actor_type="user",
            actor_id=str(user_id),
            resource_type="goal",
            resource_id=str(goal.id),
            commit=False,
        )
        await self.db.commit()
        if workflow in ("lead_to_sale", "support_resolution"):
            # These workflows operate on one lead / ticket; the goal enables them
            # and they are triggered per record via /api/leads or /api/support.
            goal.status = GoalStatus.COMPLETED.value
            await self.db.commit()
            return goal, None
        run = await WorkflowService(self.db, self.workspace_id).start(
            workflow, input_data, user_id=user_id, goal_id=goal.id
        )
        goal.workflow_run_id = run.id
        await self.db.commit()
        await self.db.refresh(goal)
        return goal, run

    async def list(self, status: str | None = None, limit: int = 50, offset: int = 0):
        return await self.repo.list(
            limit=limit, offset=offset, status=status
        ), await self.repo.count(status=status)
