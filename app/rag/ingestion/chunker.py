from __future__ import annotations

from llama_index.core.node_parser import SentenceSplitter

from app.config import settings


def get_splitter(
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> SentenceSplitter:
    """
    LlamaIndex ka SentenceSplitter — naive fixed-length split se
    behtar hai kyunke yeh sentence boundaries ka khayal rakhta hai
    (beech mein se sentence nahi katega, jahan tak possible ho).
    chunk_overlap consecutive chunks ke beech context continuity
    banaye rakhta hai.
    """
    return SentenceSplitter(
        chunk_size=chunk_size or settings.chunk_size,
        chunk_overlap=chunk_overlap or settings.chunk_overlap,
    )


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[str]:
    """
    Cleaned text ko overlapping chunks mein todta hai.
    """
    if not text.strip():
        return []

    splitter = get_splitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return splitter.split_text(text)
