from __future__ import annotations

from llama_index.embeddings.openai import OpenAIEmbedding

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_embedding_model: OpenAIEmbedding | None = None


def get_embedding_model() -> OpenAIEmbedding:
    """
    Singleton pattern — embedding model ek hi dafa initialize hota
    hai aur reuse hota hai, har call pe naya client banana wasteful hai.
    """
    global _embedding_model

    if _embedding_model is None:
        _embedding_model = OpenAIEmbedding(
            model=settings.embedding_model,
            api_key=settings.openai_api_key,
        )

    return _embedding_model


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Chunks ki batch ko embeddings mein convert karta hai.
    aget_text_embedding_batch OpenAI ke batch endpoint ko efficiently
    use karta hai — ek ek chunk embed karne se yeh zyada fast aur
    sasta (fewer API calls) hai.
    """
    if not texts:
        return []

    model = get_embedding_model()
    embeddings = await model.aget_text_embedding_batch(texts, show_progress=False)

    logger.info(f"Generated {len(embeddings)} embeddings")

    return embeddings


async def embed_query(query: str) -> list[float]:
    """
    User ke chat question ko embed karna — Phase 11 (retriever) mein
    isay use karenge query search karte waqt.
    """
    model = get_embedding_model()
    return await model.aget_query_embedding(query)
