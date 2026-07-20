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
    def __init__(self, db: AsyncSession):
        self.vector_store = PgVectorStore(db)

    async def retrieve(
        self,
        query: str,
        website_id: UUID,
        top_k: int | None = None,
    ) -> list[Chunk]:
        k = top_k or settings.top_k
        candidate_pool_size = k * 3
        filters = RetrievalFilters(website_id=website_id)

        # 1. Run Vector Search (Semantic)
        query_embedding = await embed_query(query)
        vector_candidates = await self.vector_store.similarity_search(
            query_embedding=query_embedding,
            filters=filters,
            top_k=candidate_pool_size,
        )

        # 2. Run Full-Text Search (Lexical)
        fts_candidates = await self.vector_store.full_text_search(
            query=query,
            filters=filters,
            top_k=candidate_pool_size,
        )

        # 3. Merge results using Reciprocal Rank Fusion (RRF)
        fused_chunks = self.self_rrf(
            vector_candidates, fts_candidates, target_k=candidate_pool_size
        )

        return fused_chunks

    @staticmethod
    def self_rrf(
        vector_list: list[Chunk],
        fts_list: list[Chunk],
        target_k: int,
        constant: int = 60,
    ) -> list[Chunk]:
        """
        Merges two ranked lists. RRF ranking is calculated as:
        Score = sum( 1 / (constant + rank) )
        """
        scores: dict[UUID, float] = {}

        # Rank elements from vector search
        for rank, chunk in enumerate(vector_list):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + (1.0 / (constant + rank + 1))

        # Rank elements from full-text search
        for rank, chunk in enumerate(fts_list):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + (1.0 / (constant + rank + 1))

        # Combine items and sort by the final RRF score
        all_chunks = {chunk.id: chunk for chunk in vector_list + fts_list}
        sorted_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)

        return [all_chunks[cid] for cid in sorted_ids[:target_k]]
