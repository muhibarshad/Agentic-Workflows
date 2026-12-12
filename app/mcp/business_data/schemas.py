"""Input schemas for Business Data MCP tools."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArgs(_Strict):
    pass


class ListProductsArgs(_Strict):
    query: str | None = Field(None, max_length=120)
    active_only: bool = True
    limit: int = Field(50, ge=1, le=200)


class GetProductArgs(_Strict):
    product_id: UUID


class InventoryItemArg(_Strict):
    product_id: UUID
    quantity: int = Field(..., gt=0, le=1_000_000)


class CheckInventoryArgs(_Strict):
    items: list[InventoryItemArg] = Field(..., min_length=1, max_length=100)


class SearchKnowledgeArgs(_Strict):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(5, ge=1, le=20)


class ListLeadsArgs(_Strict):
    status: str | None = None
    qualification: str | None = None
    limit: int = Field(50, ge=1, le=200)
