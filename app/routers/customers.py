"""Customer + segment APIs (Phase 2)."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.schemas.common import Page
from app.schemas.customer import (
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
    SegmentationSummary,
    SegmentCreate,
    SegmentResponse,
    SegmentUpdate,
)
from app.services.customer_service import CustomerService

router = APIRouter(prefix="/api/customers", tags=["Customers"])


@router.post(
    "/segments", response_model=SegmentResponse, status_code=status.HTTP_201_CREATED
)
async def create_segment(data: SegmentCreate, ctx: WorkspaceCtx, db: DbSession):
    return await CustomerService(db, ctx.workspace_id).create_segment(data)


@router.get("/segments", response_model=list[SegmentResponse])
async def list_segments(ctx: WorkspaceCtx, db: DbSession):
    return await CustomerService(db, ctx.workspace_id).list_segments()


@router.get("/segments/summary", response_model=list[SegmentationSummary])
async def segmentation_summary(ctx: WorkspaceCtx, db: DbSession):
    return await CustomerService(db, ctx.workspace_id).segmentation_summary()


@router.patch("/segments/{segment_id}", response_model=SegmentResponse)
async def update_segment(
    segment_id: UUID, data: SegmentUpdate, ctx: WorkspaceCtx, db: DbSession
):
    return await CustomerService(db, ctx.workspace_id).update_segment(segment_id, data)


@router.delete("/segments/{segment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_segment(segment_id: UUID, ctx: AdminCtx, db: DbSession):
    await CustomerService(db, ctx.workspace_id).delete_segment(segment_id)


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(data: CustomerCreate, ctx: WorkspaceCtx, db: DbSession):
    return await CustomerService(db, ctx.workspace_id).create_customer(data)


@router.get("", response_model=Page[CustomerResponse])
async def list_customers(
    ctx: WorkspaceCtx,
    db: DbSession,
    segment_id: UUID | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await CustomerService(db, ctx.workspace_id).list_customers(
        segment_id, limit, offset
    )
    return Page(
        items=[CustomerResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(customer_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await CustomerService(db, ctx.workspace_id).get_customer(customer_id)


@router.patch("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: UUID, data: CustomerUpdate, ctx: WorkspaceCtx, db: DbSession
):
    return await CustomerService(db, ctx.workspace_id).update_customer(
        customer_id, data
    )


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(customer_id: UUID, ctx: AdminCtx, db: DbSession):
    await CustomerService(db, ctx.workspace_id).delete_customer(customer_id)
