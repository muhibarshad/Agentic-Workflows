from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Chat


class ChatRepository:
    """
    Chat model ke DB operations — RAG query/answer history.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: UUID,
        website_id: UUID,
        question: str,
        answer: str,
        retrieved_context: str | None = None,
    ) -> Chat:
        """
        Har RAG query ke baad, chat_service (Phase 12) is method
        ko call karke question + answer ko history mein save karega.
        """
        chat = Chat(
            user_id=user_id,
            website_id=website_id,
            question=question,
            answer=answer,
            retrieved_context=retrieved_context,
        )

        self.session.add(chat)
        await self.session.commit()
        await self.session.refresh(chat)

        return chat

    async def get_by_id(self, chat_id: UUID) -> Chat | None:
        result = await self.session.execute(
            select(Chat).where(Chat.id == chat_id)
        )
        return result.scalar_one_or_none()

    async def list_by_website(
        self,
        website_id: UUID,
        user_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Chat]:
        """
        Ek website ke saath ka poora conversation history —
        user_id bhi filter mein hai taake koi aur user ka
        chat history na dekh sake.
        """
        result = await self.session.execute(
            select(Chat)
            .where(
                Chat.website_id == website_id,
                Chat.user_id == user_id,
            )
            .order_by(Chat.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_by_website(self, website_id: UUID, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Chat)
            .where(
                Chat.website_id == website_id,
                Chat.user_id == user_id,
            )
        )
        return result.scalar_one()

    async def delete(self, chat: Chat) -> None:
        await self.session.delete(chat)
        await self.session.commit()