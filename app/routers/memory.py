"""Memory APIs (Phase 8): write via policy, recall, review, provenance."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.memory.memory_manager import MemoryManager
from app.memory.provenance import SourceType, explain
from app.repositories.domain import MemoryRepository
from app.schemas.memory import (
    MemoryResponse,
    MemoryReview,
    MemoryWrite,
    MemoryWriteResult,
)

router = APIRouter(prefix="/api/memory", tags=["Memory"])


def _response(manager: MemoryManager, entry) -> MemoryResponse:
    resp = MemoryResponse.model_validate(entry)
    resp.content = "[ENCRYPTED]" if entry.is_encrypted else entry.content
    return resp


@router.post("", response_model=MemoryWriteResult, status_code=status.HTTP_201_CREATED)
async def write_memory(data: MemoryWrite, ctx: AdminCtx, db: DbSession):
    manager = MemoryManager(db, ctx.workspace_id)
    entry, decision = await manager.write(
        data.category.value,
        data.key,
        data.content,
        SourceType.USER_INPUT,
        created_by=f"user:{ctx.user.id}",
        scope_key=data.scope_key,
        business_approved=data.business_approved,
        allow_sensitive=data.allow_sensitive,
        confidence=data.confidence,
    )
    return MemoryWriteResult(
        stored=entry is not None,
        decision=decision.action.value,
        reason=decision.reason,
        memory=_response(manager, entry) if entry else None,
    )


@router.get("", response_model=list[MemoryResponse])
async def list_memory(
    ctx: WorkspaceCtx,
    db: DbSession,
    category: str | None = None,
    status: str | None = None,
    limit: int = Query(100, le=500),
):
    manager = MemoryManager(db, ctx.workspace_id)
    items = await MemoryRepository(db, ctx.workspace_id).list(
        limit=limit, category=category, status=status
    )
    return [_response(manager, e) for e in items]


@router.get("/recall")
async def recall(
    ctx: WorkspaceCtx,
    db: DbSession,
    q: str = "",
    category: str | None = None,
    limit: int = Query(10, le=50),
):
    return await MemoryManager(db, ctx.workspace_id).recall(
        q, category=category, limit=limit
    )


@router.get("/{memory_id}/provenance")
async def provenance(memory_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return explain(await MemoryManager(db, ctx.workspace_id).get(memory_id))


@router.post("/{memory_id}/review", response_model=MemoryResponse)
async def review(memory_id: UUID, data: MemoryReview, ctx: AdminCtx, db: DbSession):
    manager = MemoryManager(db, ctx.workspace_id)
    return _response(manager, await manager.review(memory_id, data.approve))


@router.post("/expire")
async def expire(ctx: AdminCtx, db: DbSession):
    return {"expired": await MemoryManager(db, ctx.workspace_id).expire()}


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(memory_id: UUID, ctx: AdminCtx, db: DbSession):
    await MemoryManager(db, ctx.workspace_id).delete(memory_id)
