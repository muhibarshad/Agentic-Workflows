from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.chunk import Chunk
from app.rag.ingestion.metadata import EnrichedChunk
from app.rag.retrieval.filters import RetrievalFilters, apply_filters

logger = get_logger(__name__)


class PgVectorStore:
    """
    pgvector-backed vector store. Interface (add / search / delete)
    jaan-boojh kar generic rakha hai — agar kabhi Qdrant switch
    karna ho, 'qdrant_store.py' isi shape ka bana ke
    ingestion_pipeline.py mein sirf ek import line badalni paregi.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_chunks(
        self, chunks: list[EnrichedChunk], embeddings: list[list[float]]
    ) -> list[Chunk]:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks aur embeddings ki length match nahi karti")

        db_chunks = [
            Chunk(
                page_id=chunk.page_id,
                website_id=chunk.website_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                source_url=chunk.source_url,
                title=chunk.title,
                embedding=embedding,
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]

        self.session.add_all(db_chunks)
        await self.session.commit()

        logger.info(f"Stored {len(db_chunks)} chunks in pgvector")

        return db_chunks

    async def delete_by_page_id(self, page_id: UUID) -> None:
        """
        Re-ingestion se pehle purane chunks hatana zaroori hai —
        warna stale (purani) information naye content ke saath
        mix hoke retrieval mein aati rahegi.
        """
        await self.session.execute(delete(Chunk).where(Chunk.page_id == page_id))
        await self.session.commit()

    async def similarity_search(
        self,
        query_embedding: list[float],
        filters: RetrievalFilters,
        top_k: int,
    ) -> list[Chunk]:
        """
        Returns: top_k chunks, similarity order mein (sabse close pehle).
        """
        stmt = (
            select(Chunk)
            .order_by(Chunk.embedding.cosine_distance(query_embedding))
            .limit(top_k)
        )

        stmt = apply_filters(stmt, filters)

        result = await self.session.execute(stmt)
        chunks = result.scalars().all()

        return chunks
