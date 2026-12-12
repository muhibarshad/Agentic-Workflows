"""Natural-language command center APIs (Phase 4)."""

from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel

from app.agents.planner_agent import PlannerAgent
from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.memory.context_assembler import ContextAssembler
from app.schemas.common import Page
from app.schemas.goal import (
    ClarificationAnswers,
    GoalPreviewResponse,
    GoalRequest,
    GoalResponse,
)
from app.schemas.workflow import WorkflowRunResponse
from app.services.goal_service import GoalService

router = APIRouter(prefix="/api/goals", tags=["Goals (Command Center)"])


class GoalExecuteResponse(BaseModel):
    goal: GoalResponse
    workflow_run: WorkflowRunResponse | None = None


@router.post(
    "/preview",
    response_model=GoalPreviewResponse,
    summary="Plan a goal without saving it",
)
async def preview(data: GoalRequest, ctx: WorkspaceCtx, db: DbSession):
    context, _ = await ContextAssembler(db, ctx.workspace_id).assemble(
        query=data.goal, include_knowledge=False, token_budget=1_000_000
    )
    result = await PlannerAgent().run({"goal": data.goal}, context)
    if not result.success:
        from app.core.exceptions import PolicyViolationError

        raise PolicyViolationError("Goal rejected: possible prompt injection detected")
    return result.output


@router.post("", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
async def submit_goal(data: GoalRequest, ctx: WorkspaceCtx, db: DbSession):
    return await GoalService(db, ctx.workspace_id).submit(data.goal, ctx.user.id)


@router.get("", response_model=Page[GoalResponse])
async def list_goals(
    ctx: WorkspaceCtx,
    db: DbSession,
    status: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await GoalService(db, ctx.workspace_id).list(status, limit, offset)
    return Page(
        items=[GoalResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{goal_id}", response_model=GoalResponse)
async def get_goal(goal_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await GoalService(db, ctx.workspace_id).get(goal_id)


@router.post("/{goal_id}/clarify", response_model=GoalResponse)
async def clarify_goal(
    goal_id: UUID, data: ClarificationAnswers, ctx: WorkspaceCtx, db: DbSession
):
    return await GoalService(db, ctx.workspace_id).clarify(goal_id, data.answers)


@router.post(
    "/{goal_id}/execute",
    response_model=GoalExecuteResponse,
    summary="Approve & execute the plan (owner/admin)",
)
async def execute_goal(goal_id: UUID, ctx: AdminCtx, db: DbSession):
    goal, run = await GoalService(db, ctx.workspace_id).execute(goal_id, ctx.user.id)
    return GoalExecuteResponse(
        goal=GoalResponse.model_validate(goal),
        workflow_run=WorkflowRunResponse.from_run(run) if run else None,
    )
