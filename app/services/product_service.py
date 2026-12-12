"""Product catalog + inventory logic (Phase 2)."""

from __future__ import annotations

import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DuplicateError, NotFoundError, ValidationError
from app.models import Product
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import ProductRepository
from app.schemas.product import (
    InventoryCheckItem,
    InventoryCheckResponse,
    InventoryCheckResult,
    ProductCreate,
    ProductUpdate,
)


def generate_sku(name: str, existing: int) -> str:
    base = re.sub(r"[^A-Z0-9]", "", name.upper())[:6] or "SKU"
    return f"{base}-{existing + 1:04d}"


class ProductService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = ProductRepository(db, workspace_id)

    async def _currency(self) -> str:
        profile = await BusinessRepository(self.db).get_by_workspace_id(
            self.workspace_id
        )
        return profile.currency if profile else "USD"

    async def create(self, data: ProductCreate, commit: bool = True) -> Product:
        payload = data.model_dump()
        payload["sku"] = payload.get("sku") or generate_sku(
            data.name, await self.repo.count()
        )
        payload["currency"] = payload.get("currency") or await self._currency()
        if await self.repo.get_by(sku=payload["sku"]):
            raise DuplicateError(f"SKU '{payload['sku']}' already exists")
        if data.cost > data.price:
            # Allowed (loss leaders exist) but surfaced via negative margin.
            pass
        return await self.repo.create(commit=commit, **payload)

    async def get(self, product_id: UUID) -> Product:
        product = await self.repo.get(product_id)
        if product is None:
            raise NotFoundError("Product not found")
        return product

    async def list(
        self,
        query: str | None = None,
        active_only: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Product], int]:
        items = await self.repo.search(query, active_only, limit, offset)
        return items, await self.repo.count()

    async def update(self, product_id: UUID, data: ProductUpdate) -> Product:
        product = await self.get(product_id)
        return await self.repo.update(product, **data.model_dump(exclude_unset=True))

    async def delete(self, product_id: UUID) -> None:
        await self.repo.delete(await self.get(product_id))

    async def adjust_stock(self, product_id: UUID, delta: int) -> Product:
        product = await self.get(product_id)
        new_qty = product.stock_quantity + delta
        if new_qty < 0:
            raise ValidationError(
                f"Insufficient stock: have {product.stock_quantity}, tried to deduct {-delta}"
            )
        return await self.repo.update(product, stock_quantity=new_qty)

    async def check_inventory(
        self, items: list[InventoryCheckItem]
    ) -> InventoryCheckResponse:
        results: list[InventoryCheckResult] = []
        for item in items:
            product = await self.get(item.product_id)
            remaining = product.stock_quantity - item.quantity
            results.append(
                InventoryCheckResult(
                    product_id=product.id,
                    name=product.name,
                    requested=item.quantity,
                    available=product.stock_quantity,
                    sufficient=remaining >= 0,
                    low_stock_after=remaining <= product.reorder_level,
                )
            )
        return InventoryCheckResponse(
            all_sufficient=all(r.sufficient for r in results), items=results
        )

    async def low_stock(self) -> list[Product]:
        products = await self.repo.search(active_only=True, limit=1000)
        return [p for p in products if p.is_low_stock]
