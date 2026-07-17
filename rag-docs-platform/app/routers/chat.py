from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.dependencies import CurrentUser, DbSession
from app.schemas.chat import ChatHistoryResponse, ChatQueryRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ask a question about a website's documentation",
)
async def ask_question(
    data: ChatQueryRequest, current_user: CurrentUser, db: DbSession
) -> ChatResponse:
    service = ChatService(db)
    return await service.ask(current_user.id, data)


@router.get(
    "/websites/{website_id}/history",
    response_model=ChatHistoryResponse,
    summary="Get chat history for a website",
)
async def get_chat_history(
    website_id: UUID,
    current_user: CurrentUser,
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ChatHistoryResponse:
    service = ChatService(db)
    return await service.get_history(
        current_user.id, website_id, limit=limit, offset=offset
    )
