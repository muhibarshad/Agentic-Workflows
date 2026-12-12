"""
Generic workspace-scoped repository.

EVERY query built here is filtered by ``workspace_id`` — this is the single
choke point that enforces tenant isolation at the query level (Phase 11).
Subclasses only declare ``model`` and add domain-specific queries.
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

ModelT = TypeVar("ModelT")


class WorkspaceScopedRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, session: AsyncSession, workspace_id: UUID):
        if workspace_id is None:
            raise ValueError("workspace_id is required for scoped repositories")
        self.session = session
        self.workspace_id = workspace_id

    def _base(self):
        return select(self.model).where(self.model.workspace_id == self.workspace_id)

    async def create(self, commit: bool = True, **fields: Any) -> ModelT:
        fields.pop("workspace_id", None)  # never trust a caller-provided tenant
        obj = self.model(workspace_id=self.workspace_id, **fields)
        self.session.add(obj)
        if commit:
            await self.session.commit()
            await self.session.refresh(obj)
        else:
            await self.session.flush()
        return obj

    async def get(self, obj_id: UUID | str) -> ModelT | None:
        if isinstance(obj_id, str):
            try:
                obj_id = UUID(obj_id)
            except ValueError:
                return None
        result = await self.session.execute(self._base().where(self.model.id == obj_id))
        return result.scalar_one_or_none()

    async def get_by(self, **filters: Any) -> ModelT | None:
        stmt = self._base()
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        result = await self.session.execute(stmt.limit(1))
        return result.scalar_one_or_none()

    async def list(
        self,
        limit: int = 50,
        offset: int = 0,
        order_by: Any = None,
        **filters: Any,
    ) -> list[ModelT]:
        stmt = self._base()
        for key, value in filters.items():
            if value is not None:
                stmt = stmt.where(getattr(self.model, key) == value)
        if order_by is None and hasattr(self.model, "created_at"):
            order_by = self.model.created_at.desc()
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        result = await self.session.execute(stmt.limit(limit).offset(offset))
        return list(result.scalars().all())

    async def count(self, **filters: Any) -> int:
        stmt = (
            select(func.count())
            .select_from(self.model)
            .where(self.model.workspace_id == self.workspace_id)
        )
        for key, value in filters.items():
            if value is not None:
                stmt = stmt.where(getattr(self.model, key) == value)
        return int((await self.session.execute(stmt)).scalar_one())

    async def update(self, obj: ModelT, commit: bool = True, **fields: Any) -> ModelT:
        fields.pop("workspace_id", None)
        fields.pop("id", None)
        for key, value in fields.items():
            if hasattr(obj, key):
                setattr(obj, key, value)
        if commit:
            await self.session.commit()
            await self.session.refresh(obj)
        else:
            await self.session.flush()
        return obj

    async def delete(self, obj: ModelT) -> None:
        await self.session.delete(obj)
        await self.session.commit()
