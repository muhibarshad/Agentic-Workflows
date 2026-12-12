"""Campaign management APIs (Phase 5)."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.models.campaign import CampaignStatus
from app.schemas.campaign import (
    CampaignActionResponse,
    CampaignCreate,
    CampaignGenerateRequest,
    CampaignResponse,
    CampaignUpdate,
)
from app.schemas.common import Page
from app.services.campaign_service import CampaignService

router = APIRouter(prefix="/api/campaigns", tags=["Campaigns"])


async def _action_response(service, outcome, quality=None) -> CampaignActionResponse:
    campaign = None
    if outcome and outcome.result and outcome.result.get("campaign_id"):
        campaign = CampaignResponse.model_validate(
            await service.get(UUID(outcome.result["campaign_id"]))
        )
    return CampaignActionResponse(
        status=outcome.status if outcome else "blocked_by_quality",
        campaign=campaign,
        approval_id=outcome.approval_id if outcome else None,
        detail=outcome.error if outcome else "Quality gate failed",
        quality=quality,
    )


@router.post(
    "", response_model=CampaignActionResponse, status_code=status.HTTP_201_CREATED
)
async def create_campaign(data: CampaignCreate, ctx: WorkspaceCtx, db: DbSession):
    service = CampaignService(db, ctx.workspace_id)
    return await _action_response(service, await service.create(data))


@router.post(
    "/generate",
    response_model=CampaignActionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Marketing agent drafts a campaign (quality-checked)",
)
async def generate_campaign(
    data: CampaignGenerateRequest, ctx: WorkspaceCtx, db: DbSession
):
    service = CampaignService(db, ctx.workspace_id)
    outcome, _, quality = await service.generate(data)
    return await _action_response(service, outcome, quality)


@router.get("", response_model=Page[CampaignResponse])
async def list_campaigns(
    ctx: WorkspaceCtx,
    db: DbSession,
    status: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await CampaignService(db, ctx.workspace_id).list(
        status, limit, offset
    )
    return Page(
        items=[CampaignResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{campaign_id}", response_model=CampaignResponse)
async def get_campaign(campaign_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await CampaignService(db, ctx.workspace_id).get(campaign_id)


@router.patch(
    "/{campaign_id}",
    response_model=CampaignResponse,
    summary="Edit a draft (budget/discount edits invalidate approvals)",
)
async def update_campaign(
    campaign_id: UUID, data: CampaignUpdate, ctx: WorkspaceCtx, db: DbSession
):
    return await CampaignService(db, ctx.workspace_id).update(campaign_id, data)


@router.post(
    "/{campaign_id}/publish",
    response_model=CampaignActionResponse,
    summary="Publish (creates an approval request; re-call with approval_id after approval)",
)
async def publish_campaign(
    campaign_id: UUID, ctx: AdminCtx, db: DbSession, approval_id: UUID | None = None
):
    service = CampaignService(db, ctx.workspace_id)
    outcome = await service.publish(campaign_id, approval_id)
    resp = await _action_response(service, outcome)
    if resp.campaign is None:
        resp.campaign = CampaignResponse.model_validate(await service.get(campaign_id))
    return resp


@router.post("/{campaign_id}/{action}", response_model=CampaignResponse)
async def change_status(campaign_id: UUID, action: str, ctx: AdminCtx, db: DbSession):
    mapping = {
        "pause": CampaignStatus.PAUSED,
        "resume": CampaignStatus.ACTIVE,
        "complete": CampaignStatus.COMPLETED,
        "cancel": CampaignStatus.CANCELLED,
    }
    if action not in mapping:
        from app.core.exceptions import NotFoundError

        raise NotFoundError(f"Unknown campaign action '{action}'")
    return await CampaignService(db, ctx.workspace_id).set_status(
        campaign_id, mapping[action]
    )
