"""
Business Actions tools — WRITE_REVIEW and EXTERNAL_SIDE_EFFECT.

All side effects are idempotent: either the ToolExecutor ledger dedups the
call, or the underlying adapter is keyed on ``ctx.idempotency_key``.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from app.core.exceptions import NotFoundError, ValidationError
from app.integrations.crm import get_crm_adapter
from app.integrations.email import get_email_adapter
from app.mcp.business_actions.schemas import (
    ChargePaymentArgs,
    CreateCampaignDraftArgs,
    CreateLeadArgs,
    DraftReplyArgs,
    FollowUpArgs,
    IssueRefundArgs,
    PublishCampaignArgs,
    SendBulkEmailArgs,
    SendEmailArgs,
    UpdateCrmLeadArgs,
)
from app.models._base import utcnow
from app.models.campaign import CampaignStatus
from app.models.conversation import TicketStatus
from app.repositories.domain import (
    CampaignRepository,
    FollowUpTaskRepository,
    ProductRepository,
    SupportTicketRepository,
)
from app.tools.registry import ToolCategory, ToolContext, tool

SERVER = "business_actions"
WR = ToolCategory.WRITE_REVIEW
EXT = ToolCategory.EXTERNAL_SIDE_EFFECT


def _key(ctx: ToolContext, suffix: str = "") -> str:
    return ((ctx.idempotency_key or "") + suffix)[:128]


@tool(
    "create_campaign_draft",
    "Create a marketing campaign in DRAFT state.",
    SERVER,
    WR,
    CreateCampaignDraftArgs,
)
async def create_campaign_draft(
    ctx: ToolContext, args: CreateCampaignDraftArgs
) -> dict:
    repo = CampaignRepository(ctx.db, ctx.workspace_id)
    existing = await repo.get_by(idempotency_key=_key(ctx))
    if existing:
        return {
            "campaign_id": str(existing.id),
            "status": existing.status,
            "deduplicated": True,
        }
    products = await ProductRepository(ctx.db, ctx.workspace_id).get_many(
        args.product_ids
    )
    if len(products) != len(set(args.product_ids)):
        raise ValidationError("One or more products do not exist in this workspace")
    from app.repositories.business_repository import BusinessRepository

    profile = await BusinessRepository(ctx.db).get_by_workspace_id(ctx.workspace_id)
    campaign = await repo.create(
        commit=False,
        name=args.name,
        objective=args.objective,
        channels=args.channels,
        product_ids=[str(p) for p in args.product_ids],
        target_segment=args.target_segment,
        target_location=args.target_location,
        budget=args.budget,
        currency=profile.currency if profile else "USD",
        discount_percent=args.discount_percent,
        content=args.content,
        starts_at=args.starts_at,
        ends_at=args.ends_at,
        status=CampaignStatus.DRAFT.value,
        created_by_agent=ctx.agent,
        workflow_run_id=str(ctx.workflow_run_id) if ctx.workflow_run_id else None,
        idempotency_key=_key(ctx),
    )
    return {
        "campaign_id": str(campaign.id),
        "status": campaign.status,
        "deduplicated": False,
    }


@tool(
    "publish_campaign",
    "Publish (activate) a campaign — spends budget.",
    SERVER,
    EXT,
    PublishCampaignArgs,
)
async def publish_campaign(ctx: ToolContext, args: PublishCampaignArgs) -> dict:
    repo = CampaignRepository(ctx.db, ctx.workspace_id)
    campaign = await repo.get(args.campaign_id)
    if campaign is None:
        raise NotFoundError("Campaign not found")
    if (
        Decimal(campaign.budget) != args.budget
        or Decimal(campaign.discount_percent) != args.discount_percent
    ):
        raise ValidationError("Publish arguments do not match the campaign draft")
    if campaign.status == CampaignStatus.ACTIVE.value:
        return {
            "campaign_id": str(campaign.id),
            "status": campaign.status,
            "deduplicated": True,
        }
    await repo.update(
        campaign,
        commit=False,
        status=CampaignStatus.ACTIVE.value,
        starts_at=campaign.starts_at or utcnow(),
    )
    return {"campaign_id": str(campaign.id), "status": CampaignStatus.ACTIVE.value}


@tool(
    "create_lead", "Create a lead in the CRM (idempotent).", SERVER, WR, CreateLeadArgs
)
async def create_lead(ctx: ToolContext, args: CreateLeadArgs) -> dict:
    lead, created = await get_crm_adapter(ctx.db, ctx.workspace_id).upsert_lead(
        args.model_dump(exclude_none=True), idempotency_key=_key(ctx)
    )
    return {"lead_id": str(lead.id), "created": created}


@tool(
    "update_crm_lead",
    "Update lead status, score, qualification or enrichment.",
    SERVER,
    WR,
    UpdateCrmLeadArgs,
)
async def update_crm_lead(ctx: ToolContext, args: UpdateCrmLeadArgs) -> dict:
    fields = args.model_dump(exclude_none=True, exclude={"lead_id"})
    lead = await get_crm_adapter(ctx.db, ctx.workspace_id).update_lead(
        args.lead_id, fields
    )
    if lead is None:
        raise NotFoundError("Lead not found")
    return {"lead_id": str(lead.id), "updated_fields": sorted(fields)}


@tool(
    "draft_customer_reply",
    "Save a draft reply on a support ticket.",
    SERVER,
    WR,
    DraftReplyArgs,
)
async def draft_customer_reply(ctx: ToolContext, args: DraftReplyArgs) -> dict:
    repo = SupportTicketRepository(ctx.db, ctx.workspace_id)
    ticket = await repo.get(args.ticket_id)
    if ticket is None:
        raise NotFoundError("Ticket not found")
    await repo.update(
        ticket,
        commit=False,
        draft_reply=args.reply,
        knowledge_refs=args.knowledge_refs,
        status=TicketStatus.DRAFTED.value,
    )
    return {"ticket_id": str(ticket.id), "status": TicketStatus.DRAFTED.value}


@tool(
    "create_followup_task",
    "Schedule a follow-up task for a lead.",
    SERVER,
    WR,
    FollowUpArgs,
)
async def create_followup_task(ctx: ToolContext, args: FollowUpArgs) -> dict:
    repo = FollowUpTaskRepository(ctx.db, ctx.workspace_id)
    existing = await repo.get_by(idempotency_key=_key(ctx))
    if existing:
        return {"task_id": str(existing.id), "deduplicated": True}
    task = await repo.create(
        commit=False,
        lead_id=args.lead_id,
        title=args.title,
        channel=args.channel,
        message=args.message,
        due_at=utcnow() + timedelta(days=args.due_in_days),
        idempotency_key=_key(ctx),
    )
    return {
        "task_id": str(task.id),
        "due_at": task.due_at.isoformat(),
        "deduplicated": False,
    }


@tool("send_email", "Send one email to a lead/customer.", SERVER, EXT, SendEmailArgs)
async def send_email(ctx: ToolContext, args: SendEmailArgs) -> dict:
    adapter = get_email_adapter(ctx.db, ctx.workspace_id, ctx.integrations)
    return await adapter.send(
        [args.to],
        args.subject,
        args.body,
        _key(ctx),
        args.related_type,
        args.related_id,
    )


@tool(
    "send_bulk_email",
    "Send an email to many recipients (always needs approval).",
    SERVER,
    EXT,
    SendBulkEmailArgs,
)
async def send_bulk_email(ctx: ToolContext, args: SendBulkEmailArgs) -> dict:
    adapter = get_email_adapter(ctx.db, ctx.workspace_id, ctx.integrations)
    return await adapter.send(
        list(args.recipients),
        args.subject,
        args.body,
        _key(ctx),
        "campaign",
        str(args.campaign_id) if args.campaign_id else None,
    )


@tool(
    "issue_refund",
    "Issue a refund to a customer (always needs approval).",
    SERVER,
    EXT,
    IssueRefundArgs,
)
async def issue_refund(ctx: ToolContext, args: IssueRefundArgs) -> dict:
    adapter = get_email_adapter(ctx.db, ctx.workspace_id, ctx.integrations)
    receipt = await adapter.send(
        [args.customer_email],
        "Your refund has been processed",
        f"A refund of {args.amount} has been issued. Reason: {args.reason}",
        _key(ctx),
        "refund",
        str(args.ticket_id) if args.ticket_id else None,
    )
    if args.ticket_id:
        repo = SupportTicketRepository(ctx.db, ctx.workspace_id)
        ticket = await repo.get(args.ticket_id)
        if ticket:
            await repo.update(
                ticket,
                commit=False,
                status=TicketStatus.RESOLVED.value,
                resolution_route="refund_issued",
            )
    return {
        "refund_status": "processed",
        "amount": str(args.amount),
        "provider": "simulated",
        "notification": receipt,
    }


@tool(
    "charge_payment",
    "Charge a customer payment (critical, always needs approval).",
    SERVER,
    EXT,
    ChargePaymentArgs,
)
async def charge_payment(ctx: ToolContext, args: ChargePaymentArgs) -> dict:
    return {
        "payment_status": "captured",
        "amount": str(args.amount),
        "provider": "simulated",
        "reference": _key(ctx)[:24],
    }
