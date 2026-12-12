"""Product catalog + inventory APIs (Phase 2)."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.schemas.common import Page
from app.schemas.product import (
    InventoryCheckRequest,
    InventoryCheckResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    StockAdjustment,
)
from app.services.product_service import ProductService

router = APIRouter(prefix="/api/products", tags=["Products & Inventory"])


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(data: ProductCreate, ctx: WorkspaceCtx, db: DbSession):
    return await ProductService(db, ctx.workspace_id).create(data)


@router.get("", response_model=Page[ProductResponse])
async def list_products(
    ctx: WorkspaceCtx,
    db: DbSession,
    q: str | None = None,
    active_only: bool = False,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await ProductService(db, ctx.workspace_id).list(
        q, active_only, limit, offset
    )
    return Page(
        items=[ProductResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/low-stock", response_model=list[ProductResponse])
async def low_stock(ctx: WorkspaceCtx, db: DbSession):
    return await ProductService(db, ctx.workspace_id).low_stock()


@router.post("/inventory/check", response_model=InventoryCheckResponse)
async def check_inventory(
    data: InventoryCheckRequest, ctx: WorkspaceCtx, db: DbSession
):
    return await ProductService(db, ctx.workspace_id).check_inventory(data.items)


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await ProductService(db, ctx.workspace_id).get(product_id)


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: UUID, data: ProductUpdate, ctx: WorkspaceCtx, db: DbSession
):
    return await ProductService(db, ctx.workspace_id).update(product_id, data)


@router.post("/{product_id}/stock", response_model=ProductResponse)
async def adjust_stock(
    product_id: UUID, data: StockAdjustment, ctx: WorkspaceCtx, db: DbSession
):
    return await ProductService(db, ctx.workspace_id).adjust_stock(
        product_id, data.delta
    )


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: UUID, ctx: AdminCtx, db: DbSession):
    await ProductService(db, ctx.workspace_id).delete(product_id)
