"""
Product — the business catalog (Phase 2).

Margin is never stored: it is derived from price and cost, so it can never
drift out of sync with them.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class Product(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("workspace_id", "sku", name="uq_products_workspace_sku"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)

    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")

    stock_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Variants (size, shade, ...) + free-form attributes.
    variants: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    attributes: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)

    @property
    def margin(self) -> Decimal:
        return Decimal(self.price) - Decimal(self.cost or 0)

    @property
    def margin_percent(self) -> float:
        price = Decimal(self.price)
        if price <= 0:
            return 0.0
        return round(float(self.margin / price * 100), 2)

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= self.reorder_level
