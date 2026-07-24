from __future__ import annotations

from uuid import UUID, uuid4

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
        3. Session ID: agar frontend ne nahi diya to auto-generate karo
           (taake Langfuse Sessions mein grouping ho jaye bina frontend ke)
        4. Query pipeline chalao (with user_id + session_id for Langfuse)
        5. Result history mein save karo
        6. Session ID response mein wapas bhejo taake frontend agle
           request mein reuse kare
        """
        website = await self.website_repo.get_by_id_and_user(data.website_id, user_id)
        if website is None:
            raise NotFoundError("Website not found")

        if website.ingestion_status != "completed":
            raise NotFoundError(
                "This website hasn't been ingested yet — run ingestion first"
            )

        # Auto-generate session_id if frontend didn't pass one
        # Format: "sess-{uuid}" — makes it easy to recognize in Langfuse dashboard
        session_id = data.session_id or f"sess-{uuid4()}"

        pipeline = QueryPipeline(self.db)
        result = await pipeline.run(
            question=data.question,
            website_id=data.website_id,
            website_name=website.name,
            user_id=user_id,
            session_id=session_id,
        )

        chat = await self.chat_repo.create(
            user_id=user_id,
            website_id=data.website_id,
            question=data.question,
            answer=result.answer,
            retrieved_context=result.retrieved_context,
        )

        logger.info(
            f"Chat saved: {chat.id} for website {data.website_id}, session={session_id}"
        )

        # Chat model mein session_id field nahi hai, isliye manually construct
        # karte hain response — model_validate chat object se fields le lo,
        # phir session_id extra add kar do.
        chat_data = ChatResponse.model_validate(chat)
        chat_data.session_id = session_id
        return chat_data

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
