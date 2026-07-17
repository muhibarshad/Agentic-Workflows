from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.logging import get_logger
from app.llm.llm_client import LLMClient
from app.prompts.rag_prompt import RetrievedChunk, build_rag_prompt
from app.prompts.system_prompt import build_system_prompt
from app.rag.retrieval.reranker import async_rerank_chunks
from app.rag.retrieval.retriever import Retriever

logger = get_logger(__name__)


@dataclass
class QueryResult:
    """
    Query pipeline ka final output — chat_service isay seedha
    DB (Chat model) mein save karega.
    """

    answer: str
    retrieved_context: str


class QueryPipeline:
    """
    Poora RAG query flow ek jagah: retrieve -> rerank -> prompt build
    -> LLM call. chat_service sirf isay call karega, RAG ki koi bhi
    internal machinery service layer mein leak nahi hogi.
    """

    def __init__(self, db: AsyncSession):
        self.retriever = Retriever(db)
        self.llm_client = LLMClient()

    async def run(
        self,
        question: str,
        website_id: UUID,
        website_name: str | None = None,
    ) -> QueryResult:
        # 1. Retrieve — broad candidate pool vector similarity se
        candidates = await self.retriever.retrieve(question, website_id)

        # 2. Rerank — best top_k, precise order mein
        top_chunks = await async_rerank_chunks(
            question, candidates, top_k=settings.top_k
        )

        # 3. Prompt build
        retrieved_chunks = [
            RetrievedChunk(
                content=chunk.content,
                source_url=chunk.source_url,
                title=chunk.title,
            )
            for chunk in top_chunks
        ]

        system_prompt = build_system_prompt(website_name)
        user_prompt = build_rag_prompt(question, retrieved_chunks)

        # 4. LLM call
        answer = await self.llm_client.generate(system_prompt, user_prompt)

        context_summary = self._build_context_summary(top_chunks)

        logger.info(f"Query answered using {len(top_chunks)} chunks")

        return QueryResult(answer=answer, retrieved_context=context_summary)

    @staticmethod
    def _build_context_summary(chunks: list) -> str:
        """
        Chat history (retrieved_context field) ke liye ek readable
        summary — transparency ke liye ke answer kin sources se bana.
        """
        if not chunks:
            return "No relevant chunks were retrieved."

        lines = [
            f"- {chunk.source_url} (chunk #{chunk.chunk_index})" for chunk in chunks
        ]
        return "\n".join(lines)
