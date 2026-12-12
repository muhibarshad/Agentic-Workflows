"""Business knowledge base APIs (Phase 2) — upload triggers local embedding."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import AdminCtx, DbSession, WorkspaceCtx
from app.schemas.common import Page
from app.schemas.knowledge import (
    KnowledgeCreate,
    KnowledgeResponse,
    KnowledgeSearchResponse,
)
from app.services.knowledge_service import KnowledgeService

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge Base"])


@router.post("", response_model=KnowledgeResponse, status_code=status.HTTP_201_CREATED)
async def create_source(data: KnowledgeCreate, ctx: WorkspaceCtx, db: DbSession):
    return await KnowledgeService(db, ctx.workspace_id).create(data)


@router.get("", response_model=Page[KnowledgeResponse])
async def list_sources(
    ctx: WorkspaceCtx,
    db: DbSession,
    source_type: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    items, total = await KnowledgeService(db, ctx.workspace_id).list(
        source_type, limit, offset
    )
    return Page(
        items=[KnowledgeResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/search", response_model=KnowledgeSearchResponse)
async def search(
    ctx: WorkspaceCtx,
    db: DbSession,
    q: str = Query(..., min_length=2),
    top_k: int = Query(5, le=20),
):
    hits = await KnowledgeService(db, ctx.workspace_id).search(q, top_k)
    return KnowledgeSearchResponse(query=q, hits=hits)


@router.get("/{source_id}", response_model=KnowledgeResponse)
async def get_source(source_id: UUID, ctx: WorkspaceCtx, db: DbSession):
    return await KnowledgeService(db, ctx.workspace_id).get(source_id)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(source_id: UUID, ctx: AdminCtx, db: DbSession):
    await KnowledgeService(db, ctx.workspace_id).delete(source_id)
