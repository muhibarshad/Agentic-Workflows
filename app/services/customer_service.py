"""Customer + segment management and segmentation summaries (Phase 2)."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import Customer, CustomerSegment
from app.repositories.domain import CustomerRepository, CustomerSegmentRepository
from app.schemas.customer import (
    CustomerCreate,
    CustomerUpdate,
    SegmentationSummary,
    SegmentCreate,
    SegmentUpdate,
)


class CustomerService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.segments = CustomerSegmentRepository(db, workspace_id)
        self.customers = CustomerRepository(db, workspace_id)

    # ── segments ──
    async def create_segment(
        self, data: SegmentCreate, commit: bool = True
    ) -> CustomerSegment:
        return await self.segments.create(commit=commit, **data.model_dump())

    async def get_segment(self, segment_id: UUID) -> CustomerSegment:
        seg = await self.segments.get(segment_id)
        if seg is None:
            raise NotFoundError("Customer segment not found")
        return seg

    async def list_segments(self, limit: int = 100, offset: int = 0):
        return await self.segments.list(limit=limit, offset=offset)

    async def update_segment(
        self, segment_id: UUID, data: SegmentUpdate
    ) -> CustomerSegment:
        seg = await self.get_segment(segment_id)
        return await self.segments.update(seg, **data.model_dump(exclude_unset=True))

    async def delete_segment(self, segment_id: UUID) -> None:
        await self.segments.delete(await self.get_segment(segment_id))

    # ── customers ──
    async def create_customer(self, data: CustomerCreate) -> Customer:
        if data.segment_id:
            await self.get_segment(data.segment_id)  # tenant check
        return await self.customers.create(**data.model_dump())

    async def get_customer(self, customer_id: UUID) -> Customer:
        c = await self.customers.get(customer_id)
        if c is None:
            raise NotFoundError("Customer not found")
        return c

    async def list_customers(
        self, segment_id: UUID | None = None, limit: int = 100, offset: int = 0
    ):
        items = await self.customers.list(
            limit=limit, offset=offset, segment_id=segment_id
        )
        return items, await self.customers.count(segment_id=segment_id)

    async def update_customer(
        self, customer_id: UUID, data: CustomerUpdate
    ) -> Customer:
        c = await self.get_customer(customer_id)
        payload = data.model_dump(exclude_unset=True)
        if payload.get("segment_id"):
            await self.get_segment(payload["segment_id"])
        return await self.customers.update(c, **payload)

    async def delete_customer(self, customer_id: UUID) -> None:
        await self.customers.delete(await self.get_customer(customer_id))

    async def segmentation_summary(self) -> list[SegmentationSummary]:
        segments = {s.id: s.name for s in await self.segments.list(limit=1000)}
        buckets: dict = defaultdict(lambda: {"n": 0, "ltv": Decimal(0), "orders": 0})
        for c in await self.customers.list(limit=10_000):
            b = buckets[c.segment_id]
            b["n"] += 1
            b["ltv"] += Decimal(c.lifetime_value or 0)
            b["orders"] += c.total_orders
        return [
            SegmentationSummary(
                segment_id=sid,
                segment_name=segments.get(sid, "Unsegmented") if sid else "Unsegmented",
                customers=b["n"],
                total_lifetime_value=b["ltv"],
                avg_orders=round(b["orders"] / b["n"], 2) if b["n"] else 0.0,
            )
            for sid, b in buckets.items()
        ]
