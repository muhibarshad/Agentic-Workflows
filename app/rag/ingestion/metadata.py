from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass
class EnrichedChunk:
    """
    Ek chunk + uska poora source metadata. Embedder aur vector store
    dono isi shape ko consume karenge — poori pipeline mein yeh hi
    "currency" hai (jaise crawler mein ParsedPage tha).
    """

    website_id: UUID
    page_id: UUID
    chunk_index: int
    content: str
    source_url: str
    title: str | None = None


def build_chunks_metadata(
    *,
    website_id: UUID,
    page_id: UUID,
    source_url: str,
    title: str | None,
    chunks: list[str],
) -> list[EnrichedChunk]:
    """
    Plain text chunks ko unke source info ke saath enrich karta hai.
    Yeh metadata baad mein chat mein kaam aayega — jab LLM jawab de,
    to "yeh answer is URL se aaya" bhi bata sakenge.
    """
    return [
        EnrichedChunk(
            website_id=website_id,
            page_id=page_id,
            chunk_index=idx,
            content=chunk_content,
            source_url=source_url,
            title=title,
        )
        for idx, chunk_content in enumerate(chunks)
    ]
