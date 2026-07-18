from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.page import Page
from app.rag.embedding.embedder import embed_texts
from app.rag.ingestion.chunker import chunk_text
from app.rag.ingestion.cleaner import clean_markdown
from app.rag.ingestion.metadata import build_chunks_metadata
from app.rag.vectorstores.pgvector_store import PgVectorStore

logger = get_logger(__name__)


class IngestionPipeline:
    """
    Ek page ko end-to-end RAG-ready banata hai:
    clean -> chunk -> metadata attach -> embed -> vector store.

    Yeh crawling se jaan-boojh kar decoupled hai — crawl aur ingest
    do alag steps hain. Fayda: agar tum CHUNK_SIZE badlo, sirf
    ingestion dobara chalani hogi, poori website recrawl nahi karni.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.vector_store = PgVectorStore(db)

    async def ingest_page(self, page: Page) -> int:
        """
        Returns: kitne chunks create hue.
        """
        # Idempotency: agar yeh page dobara ingest ho raha hai,
        # purane chunks pehle hata do
        await self.vector_store.delete_by_page_id(page.id)

        cleaned_text = clean_markdown(page.markdown)
        if not cleaned_text.strip():
            logger.warning(f"Page has no content after cleaning: {page.url}")
            return 0

        raw_chunks = chunk_text(cleaned_text)
        if not raw_chunks:
            logger.warning(f"Page produced no chunks: {page.url}")
            return 0

        enriched_chunks = build_chunks_metadata(
            website_id=page.website_id,
            page_id=page.id,
            source_url=page.url,
            title=page.title,
            chunks=raw_chunks,
        )

        texts = [chunk.content for chunk in enriched_chunks]
        embeddings = await embed_texts(texts)

        await self.vector_store.add_chunks(enriched_chunks, embeddings)

        logger.info(f"Ingested page {page.url}: {len(enriched_chunks)} chunks")

        return len(enriched_chunks)

    async def ingest_pages(self, pages: list[Page]) -> int:
        """
        Ek website ke saare pages ko concurrently ingest karta hai (embeddings fetch
        karna concurrent hai, jabke database writes safe sequential chain mein hain).
        Returns: total chunks created.
        """
        import asyncio

        # 1. Sabhi pages ko chunk aur prepare karein
        prepared_pages = []
        for page in pages:
            cleaned_text = clean_markdown(page.markdown)
            if not cleaned_text.strip():
                logger.warning(f"Page has no content after cleaning: {page.url}")
                continue

            raw_chunks = chunk_text(cleaned_text)
            if not raw_chunks:
                logger.warning(f"Page produced no chunks: {page.url}")
                continue

            enriched_chunks = build_chunks_metadata(
                website_id=page.website_id,
                page_id=page.id,
                source_url=page.url,
                title=page.title,
                chunks=raw_chunks,
            )
            prepared_pages.append((page, enriched_chunks))

        if not prepared_pages:
            return 0

        # 2. Embeddings ki production concurrent asyncio.gather se karein (network bottleneck optimization)
        async def _embed_page_chunks(enriched_chunks):
            texts = [chunk.content for chunk in enriched_chunks]
            return await embed_texts(texts)

        embedding_tasks = [
            _embed_page_chunks(enriched) for _, enriched in prepared_pages
        ]
        all_embeddings = await asyncio.gather(*embedding_tasks)

        # 3. Chunks aur embeddings database mein write karein sequentially (DB session collision se bachne ke liye)
        total_chunks = 0
        for (page, enriched_chunks), embeddings in zip(prepared_pages, all_embeddings):
            await self.vector_store.delete_by_page_id(page.id)
            await self.vector_store.add_chunks(enriched_chunks, embeddings)
            total_chunks += len(enriched_chunks)
            logger.info(f"Ingested page {page.url}: {len(enriched_chunks)} chunks")

        return total_chunks
