"""
Business knowledge base (Phase 2/9): upload -> injection scan -> chunk ->
embed (local hashing embedder) -> hybrid search (cosine + keyword overlap).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models import KnowledgeSource
from app.models.knowledge_source import EmbeddingStatus
from app.rag.embedding.local_embedder import cosine, get_local_embedder, tokenize
from app.repositories.domain import KnowledgeChunkRepository, KnowledgeSourceRepository
from app.schemas.knowledge import KnowledgeCreate, KnowledgeSearchHit
from app.utils.sanitizers import detect_prompt_injection

logger = get_logger(__name__)


def chunk_text(text: str, max_words: int = 120, overlap: int = 20) -> list[str]:
    """Paragraph-aware word-window chunker."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buffer: list[str] = []
    for para in paragraphs:
        words = para.split()
        if len(buffer) + len(words) <= max_words:
            buffer.extend(words)
            continue
        if buffer:
            chunks.append(" ".join(buffer))
            buffer = buffer[-overlap:] if overlap else []
        while len(words) > max_words:
            chunks.append(" ".join(buffer + words[: max_words - len(buffer)]))
            words = words[max_words - len(buffer) - overlap :]
            buffer = []
        buffer.extend(words)
    if buffer:
        chunks.append(" ".join(buffer))
    return chunks


class KnowledgeService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.sources = KnowledgeSourceRepository(db, workspace_id)
        self.chunks = KnowledgeChunkRepository(db, workspace_id)
        self.embedder = get_local_embedder()

    async def create(
        self, data: KnowledgeCreate, commit: bool = True
    ) -> KnowledgeSource:
        injection = detect_prompt_injection(data.content)
        source = await self.sources.create(
            commit=False,
            title=data.title,
            source_type=data.source_type.value,
            content=data.content,
            tags=data.tags,
            flagged_injection=injection.is_injection,
        )
        if injection.is_injection:
            logger.warning(
                f"Knowledge source {source.id} flagged for prompt injection: {injection.matched}"
            )
        await self.embed_source(source)
        if commit:
            await self.db.commit()
            await self.db.refresh(source)
        return source

    async def embed_source(self, source: KnowledgeSource) -> int:
        """Upload triggers embedding. Flagged (injected) sources are stored for
        review but NOT embedded, so agents can never retrieve them."""
        await self.chunks.delete_for_source(source.id)
        if source.flagged_injection:
            source.embedding_status = EmbeddingStatus.FAILED.value
            source.chunk_count = 0
            return 0
        pieces = chunk_text(source.content)
        for i, piece in enumerate(pieces):
            await self.chunks.create(
                commit=False,
                source_id=source.id,
                chunk_index=i,
                content=piece,
                embedding=self.embedder.embed(f"{source.title}\n{piece}"),
            )
        source.embedding_status = EmbeddingStatus.EMBEDDED.value
        source.chunk_count = len(pieces)
        return len(pieces)

    async def get(self, source_id: UUID) -> KnowledgeSource:
        src = await self.sources.get(source_id)
        if src is None:
            raise NotFoundError("Knowledge source not found")
        return src

    async def list(
        self, source_type: str | None = None, limit: int = 100, offset: int = 0
    ):
        items = await self.sources.list(
            limit=limit, offset=offset, source_type=source_type
        )
        return items, await self.sources.count(source_type=source_type)

    async def delete(self, source_id: UUID) -> None:
        await self.sources.delete(await self.get(source_id))

    async def search(
        self, query: str, top_k: int = 5, min_score: float = 0.05
    ) -> list[KnowledgeSearchHit]:
        qvec = self.embedder.embed(query)
        qtokens = set(tokenize(query))
        sources = {s.id: s for s in await self.sources.list(limit=10_000)}
        scored: list[KnowledgeSearchHit] = []
        for chunk in await self.chunks.all_chunks():
            src = sources.get(chunk.source_id)
            if src is None or src.flagged_injection:
                continue
            ctokens = set(tokenize(chunk.content + " " + src.title))
            overlap = len(qtokens & ctokens) / max(len(qtokens), 1)
            score = 0.6 * cosine(qvec, chunk.embedding) + 0.4 * overlap
            if score >= min_score:
                scored.append(
                    KnowledgeSearchHit(
                        source_id=src.id,
                        title=src.title,
                        source_type=src.source_type,
                        content=chunk.content,
                        score=round(score, 4),
                    )
                )
        scored.sort(key=lambda h: h.score, reverse=True)
        # one best chunk per source keeps answers diverse
        seen: set = set()
        unique = []
        for hit in scored:
            if hit.source_id in seen:
                continue
            seen.add(hit.source_id)
            unique.append(hit)
        return unique[:top_k]
