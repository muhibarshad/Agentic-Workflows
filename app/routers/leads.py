"""Lead pipeline APIs (Phase 5/9)."""

from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.schemas.common import Page
from app.schemas.lead import (
    FollowUpResponse,
    LeadCreate,
    LeadResponse,
    LeadScorePreview,
    LeadUpdate,
)
from app.schemas.workflow import WorkflowRunResponse
from app.services.lead_service import LeadService

router = APIRouter(prefix="/api/leads", tags=["Leads"])


class LeadCreatedResponse(BaseModel):
    lead: LeadResponse
    workflow_run: WorkflowRunResponse | None = None


@router.post(
    "", response_model=LeadCreatedResponse, status_code=status.HTTP_201_CREATED
)
async def create_lead(data: LeadCreate, ctx: WorkspaceCtx, db: DbSession):
    lead, run = await LeadService(db, ctx.workspace_id).create(data, ctx.user.id)
    return LeadCreatedResponse(
        lead=LeadResponse.model_validate(lead),
        workflow_run=WorkflowRunResponse.from_run(run) if run else None,
    )


@router.get("", response_model=Page[LeadResponse])
async def list_leads(
    ctx: WorkspaceCtx,
    db: DbSession,
    status: str | None = None,
    qualification: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await LeadService(db, ctx.workspace_id).list(
        status, qualification, limit, offset
    )
    return Page(
        items=[LeadResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/followups", response_model=list[FollowUpResponse])
async def list_followups(ctx: WorkspaceCtx, db: DbSession, lead_id: UUID | None = None):
    return await LeadService(db, ctx.workspace_id).followups(lead_id)


@router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(lead_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await LeadService(db, ctx.workspace_id).get(lead_id)


@router.get(
    "/{lead_id}/score",
    response_model=LeadScorePreview,
    summary="Preview BANT score (no side effects)",
)
async def score_lead(lead_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await LeadService(db, ctx.workspace_id).score_preview(lead_id)


@router.post(
    "/{lead_id}/process", response_model=WorkflowRunResponse, summary="Run lead_to_sale"
)
async def process_lead(lead_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    run = await LeadService(db, ctx.workspace_id).process(lead_id, ctx.user.id)
    return WorkflowRunResponse.from_run(run)


@router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: UUID, data: LeadUpdate, ctx: WorkspaceCtx, db: DbSession
):
    return await LeadService(db, ctx.workspace_id).update(lead_id, data)


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lead(lead_id: UUID, ctx: AdminCtx, db: DbSession):
    await LeadService(db, ctx.workspace_id).delete(lead_id)
