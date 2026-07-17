from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.logging import get_logger
from app.models.chunk import Chunk
from app.rag.embedding.embedder import embed_query
from app.rag.retrieval.filters import RetrievalFilters
from app.rag.vectorstores.pgvector_store import PgVectorStore

logger = get_logger(__name__)


class Retriever:
    """
    Query pipeline ka pehla step: user ke sawaal ko embed karke
    vector store se relevant candidate chunks laata hai.
    """

    def __init__(self, db: AsyncSession):
        self.vector_store = PgVectorStore(db)

    async def retrieve(
        self,
        query: str,
        website_id: UUID,
        top_k: int | None = None,
    ) -> list[Chunk]:
        """
        Returns: top_k se zyada candidates (reranker ke liye ek bara
        pool), similarity order mein (sabse close pehle).
        """
        query_embedding = await embed_query(query)

        k = top_k or settings.top_k

        # Reranker ko choose karne ke liye options chahiye — sirf
        # exact top_k mangwa ke rerank karne ka faida nahi, isliye
        # 3x bara pool fetch karte hain.
        candidate_pool_size = k * 3

        filters = RetrievalFilters(website_id=website_id)

        chunks = await self.vector_store.similarity_search(
            query_embedding=query_embedding,
            filters=filters,
            top_k=candidate_pool_size,
        )

        logger.info(f"Retrieved {len(chunks)} candidate chunks for query")

        return chunks
