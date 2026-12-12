"""Support ticket APIs (Phase 5/9)."""

from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel

from app.dependencies import DbSession, WorkspaceCtx
from app.schemas.common import Page
from app.schemas.support import (
    TicketClassification,
    TicketCreate,
    TicketReply,
    TicketResponse,
)
from app.schemas.workflow import WorkflowRunResponse
from app.services.support_service import SupportService

router = APIRouter(prefix="/api/support", tags=["Support"])


class TicketCreatedResponse(BaseModel):
    ticket: TicketResponse
    workflow_run: WorkflowRunResponse | None = None


class TicketReplyResponse(BaseModel):
    ticket: TicketResponse
    send_status: str | None = None
    approval_id: str | None = None


@router.post(
    "/tickets",
    response_model=TicketCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_ticket(data: TicketCreate, ctx: WorkspaceCtx, db: DbSession):
    ticket, run = await SupportService(db, ctx.workspace_id).create(data, ctx.user.id)
    return TicketCreatedResponse(
        ticket=TicketResponse.model_validate(ticket),
        workflow_run=WorkflowRunResponse.from_run(run) if run else None,
    )


@router.get("/tickets", response_model=Page[TicketResponse])
async def list_tickets(
    ctx: WorkspaceCtx,
    db: DbSession,
    status: str | None = None,
    intent: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await SupportService(db, ctx.workspace_id).list(
        status, intent, limit, offset
    )
    return Page(
        items=[TicketResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
async def get_ticket(ticket_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await SupportService(db, ctx.workspace_id).get(ticket_id)


@router.get(
    "/tickets/{ticket_id}/classify",
    response_model=TicketClassification,
    summary="Preview classification + KB-grounded draft (no side effects)",
)
async def classify_ticket(ticket_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await SupportService(db, ctx.workspace_id).classify(ticket_id)


@router.post("/tickets/{ticket_id}/process", response_model=WorkflowRunResponse)
async def process_ticket(ticket_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return WorkflowRunResponse.from_run(
        await SupportService(db, ctx.workspace_id).process(ticket_id, ctx.user.id)
    )


@router.post("/tickets/{ticket_id}/reply", response_model=TicketReplyResponse)
async def reply_ticket(
    ticket_id: UUID, data: TicketReply, ctx: WorkspaceCtx, db: DbSession
):
    ticket, outcome = await SupportService(db, ctx.workspace_id).reply(
        ticket_id, data.reply, data.send
    )
    return TicketReplyResponse(
        ticket=TicketResponse.model_validate(ticket),
        send_status=outcome.status if outcome else None,
        approval_id=outcome.approval_id if outcome else None,
    )


@router.post("/tickets/{ticket_id}/close", response_model=TicketResponse)
async def close_ticket(ticket_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await SupportService(db, ctx.workspace_id).close(ticket_id)
