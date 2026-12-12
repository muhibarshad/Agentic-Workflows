"""Approval queue APIs (Phase 7): list, approve, reject, escalate, execute."""

from uuid import UUID

from fastapi import APIRouter, Query

from app.core.exceptions import ConflictError
from app.dependencies import DbSession, WorkspaceCtx
from app.schemas.approval import (
    ApprovalDecision,
    ApprovalDecisionResponse,
    ApprovalResponse,
)
from app.services.approval_service import ApprovalService
from app.services.workflow_service import WorkflowService
from app.tools.executor import ToolExecutor

router = APIRouter(prefix="/api/approvals", tags=["Approvals (HITL)"])


@router.get("", response_model=list[ApprovalResponse])
async def list_approvals(
    ctx: WorkspaceCtx,
    db: DbSession,
    status: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    return await ApprovalService(db, ctx.workspace_id).list(status, limit, offset)


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval(approval_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await ApprovalService(db, ctx.workspace_id).get(approval_id)


async def _decide(approval_id, ctx, db, approve: bool, note: str | None):
    approval = await ApprovalService(db, ctx.workspace_id).decide(
        approval_id, ctx.user, approve, note
    )
    run = await WorkflowService(db, ctx.workspace_id).resume_for_approval(
        approval.id, "approved" if approve else "rejected"
    )
    await db.refresh(approval)
    return ApprovalDecisionResponse(
        approval=ApprovalResponse.model_validate(approval),
        workflow_run_id=run.id if run else None,
        workflow_status=run.status if run else None,
    )


@router.post("/{approval_id}/approve", response_model=ApprovalDecisionResponse)
async def approve(
    approval_id: UUID, data: ApprovalDecision, ctx: WorkspaceCtx, db: DbSession
):
    return await _decide(approval_id, ctx, db, True, data.note)


@router.post("/{approval_id}/reject", response_model=ApprovalDecisionResponse)
async def reject(
    approval_id: UUID, data: ApprovalDecision, ctx: WorkspaceCtx, db: DbSession
):
    return await _decide(approval_id, ctx, db, False, data.note)


@router.post("/{approval_id}/escalate", response_model=ApprovalResponse)
async def escalate(
    approval_id: UUID, data: ApprovalDecision, ctx: WorkspaceCtx, db: DbSession
):
    return await ApprovalService(db, ctx.workspace_id).escalate(
        approval_id, ctx.user, data.note
    )


@router.post(
    "/{approval_id}/execute",
    summary="Execute an approved action that is not tied to a workflow",
)
async def execute_approved(approval_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    approval = await ApprovalService(db, ctx.workspace_id).get(approval_id)
    if approval.workflow_run_id is not None:
        raise ConflictError(
            "This approval belongs to a workflow run; it resumes automatically"
        )
    ctx.require("owner", "admin")
    outcome = await ToolExecutor(db, ctx.workspace_id).call(
        approval.requested_by,
        approval.action,
        approval.arguments,
        approval_id=approval.id,
    )
    return outcome.to_dict()
