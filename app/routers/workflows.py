"""Workflow trigger, status, resume and visualization APIs (Phase 3)."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.schemas.common import Page
from app.schemas.workflow import (
    CheckpointResponse,
    ResumeRequest,
    WorkflowDefinitionResponse,
    WorkflowRunDetail,
    WorkflowRunRequest,
    WorkflowRunResponse,
)
from app.services.workflow_service import WorkflowService

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])


@router.get("/definitions", response_model=list[WorkflowDefinitionResponse])
async def definitions(ctx: WorkspaceCtx):
    return [
        WorkflowDefinitionResponse(
            name=d.name,
            version=d.version,
            description=d.description,
            input_schema=d.input_schema,
            graph=d.graph().describe(),
        )
        for d in WorkflowService.definitions().values()
    ]


@router.post(
    "/runs", response_model=WorkflowRunResponse, status_code=status.HTTP_201_CREATED
)
async def start_run(data: WorkflowRunRequest, ctx: WorkspaceCtx, db: DbSession):
    run = await WorkflowService(db, ctx.workspace_id).start(
        data.workflow, data.input, user_id=ctx.user.id
    )
    return WorkflowRunResponse.from_run(run)


@router.get("/runs", response_model=Page[WorkflowRunResponse])
async def list_runs(
    ctx: WorkspaceCtx,
    db: DbSession,
    status: str | None = None,
    workflow: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await WorkflowService(db, ctx.workspace_id).list(
        status, workflow, limit, offset
    )
    return Page(
        items=[WorkflowRunResponse.from_run(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/runs/{run_id}", response_model=WorkflowRunDetail)
async def get_run(run_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    run = await WorkflowService(db, ctx.workspace_id).get(run_id)
    detail = WorkflowRunDetail.model_validate(run)
    detail.report = (run.state or {}).get("report")
    detail.trace = (run.state or {}).get("_trace", [])
    return detail


@router.get("/runs/{run_id}/checkpoints", response_model=list[CheckpointResponse])
async def checkpoints(run_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await WorkflowService(db, ctx.workspace_id).checkpoints_for(run_id)


@router.post("/runs/{run_id}/resume", response_model=WorkflowRunResponse)
async def resume_run(run_id: UUID, data: ResumeRequest, ctx: AdminCtx, db: DbSession):
    return WorkflowRunResponse.from_run(
        await WorkflowService(db, ctx.workspace_id).resume(run_id, data.resume)
    )


@router.post("/runs/{run_id}/cancel", response_model=WorkflowRunResponse)
async def cancel_run(run_id: UUID, ctx: AdminCtx, db: DbSession):
    return WorkflowRunResponse.from_run(
        await WorkflowService(db, ctx.workspace_id).cancel(run_id)
    )
