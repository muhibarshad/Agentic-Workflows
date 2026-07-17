from __future__ import annotations

from llama_index.core.node_parser import SentenceSplitter

from app.config import settings


def get_splitter() -> SentenceSplitter:
    """
    LlamaIndex ka SentenceSplitter — naive fixed-length split se
    behtar hai kyunke yeh sentence boundaries ka khayal rakhta hai
    (beech mein se sentence nahi katega, jahan tak possible ho).
    chunk_overlap consecutive chunks ke beech context continuity
    banaye rakhta hai.
    """
    return SentenceSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )


def chunk_text(text: str) -> list[str]:
    """
    Cleaned text ko overlapping chunks mein todta hai.
    """
    if not text.strip():
        return []

    splitter = get_splitter()
    return splitter.split_text(text)
