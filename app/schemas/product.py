from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import SanitizedModel


class ProductCreate(SanitizedModel):
    name: str = Field(..., min_length=1, max_length=255)
    sku: str | None = Field(None, max_length=64)
    description: str | None = Field(None, max_length=5000)
    category: str | None = Field(None, max_length=120)
    price: Decimal = Field(..., ge=0)
    cost: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str | None = Field(None, min_length=3, max_length=3)
    stock_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=10, ge=0)
    is_active: bool = True
    variants: list[dict] = Field(default_factory=list)
    attributes: dict = Field(default_factory=dict)

    @field_validator("currency")
    @classmethod
    def upper(cls, v):
        return v.upper() if v else v


class ProductUpdate(SanitizedModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    category: str | None = None
    price: Decimal | None = Field(None, ge=0)
    cost: Decimal | None = Field(None, ge=0)
    stock_quantity: int | None = Field(None, ge=0)
    reorder_level: int | None = Field(None, ge=0)
    is_active: bool | None = None
    variants: list[dict] | None = None
    attributes: dict | None = None


class StockAdjustment(BaseModel):
    delta: int = Field(..., description="Positive to restock, negative to deduct")
    reason: str | None = Field(None, max_length=255)


class ProductResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    sku: str
    description: str | None
    category: str | None
    price: Decimal
    cost: Decimal
    currency: str
    stock_quantity: int
    reorder_level: int
    is_active: bool
    variants: list[dict]
    attributes: dict
    margin: Decimal
    margin_percent: float
    is_low_stock: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InventoryCheckItem(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)


class InventoryCheckRequest(BaseModel):
    items: list[InventoryCheckItem]

    @model_validator(mode="after")
    def non_empty(self):
        if not self.items:
            raise ValueError("items must not be empty")
        return self


class InventoryCheckResult(BaseModel):
    product_id: UUID
    name: str
    requested: int
    available: int
    sufficient: bool
    low_stock_after: bool


class InventoryCheckResponse(BaseModel):
    all_sufficient: bool
    items: list[InventoryCheckResult]
