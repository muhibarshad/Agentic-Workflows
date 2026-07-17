from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.rag.pipelines.query_pipeline import QueryPipeline
from app.repositories.chat_repository import ChatRepository
from app.repositories.website_repository import WebsiteRepository
from app.schemas.chat import ChatHistoryResponse, ChatQueryRequest, ChatResponse

logger = get_logger(__name__)


class ChatService:
    """
    Chat vertical ka business logic: ownership verify, query pipeline
    trigger, result ko history mein persist, history fetch.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.chat_repo = ChatRepository(db)
        self.website_repo = WebsiteRepository(db)

    async def ask(self, user_id: UUID, data: ChatQueryRequest) -> ChatResponse:
        """
        1. Website ownership verify (aur uska naam le lo, prompt
           personalize karne ke liye)
        2. Ingestion complete hai ya nahi check karo — warna user ko
           confusing "no context found" jawab milega
        3. Query pipeline chalao
        4. Result history mein save karo
        """
        website = await self.website_repo.get_by_id_and_user(data.website_id, user_id)
        if website is None:
            raise NotFoundError("Website not found")

        if website.ingestion_status != "completed":
            raise NotFoundError(
                "This website hasn't been ingested yet — run ingestion first"
            )

        pipeline = QueryPipeline(self.db)
        result = await pipeline.run(
            question=data.question,
            website_id=data.website_id,
            website_name=website.name,
        )

        chat = await self.chat_repo.create(
            user_id=user_id,
            website_id=data.website_id,
            question=data.question,
            answer=result.answer,
            retrieved_context=result.retrieved_context,
        )

        logger.info(f"Chat saved: {chat.id} for website {data.website_id}")

        return ChatResponse.model_validate(chat)

    async def get_history(
        self,
        user_id: UUID,
        website_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> ChatHistoryResponse:
        website = await self.website_repo.get_by_id_and_user(website_id, user_id)
        if website is None:
            raise NotFoundError("Website not found")

        chats = await self.chat_repo.list_by_website(
            website_id, user_id, limit=limit, offset=offset
        )
        count = await self.chat_repo.count_by_website(website_id, user_id)

        return ChatHistoryResponse(
            items=[ChatResponse.model_validate(chat) for chat in chats],
            count=count,
        )
