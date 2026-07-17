from __future__ import annotations

import re

from app.models.chunk import Chunk

_WORD_RE = re.compile(r"[a-zA-Z0-9]+")


def _tokenize(text: str) -> set[str]:
    return {word.lower() for word in _WORD_RE.findall(text)}


def _lexical_overlap_score(query_tokens: set[str], chunk_content: str) -> float:
    """
    Kitne query words is chunk mein directly mojood hain. Yeh signal
    tab kaam aata hai jab vector similarity do chunks ke beech close
    ho, lekin sirf ek mein actual matching keywords hon (jaise exact
    function/config names — jo embeddings kabhi kabhi "smooth" kar
    dete hain aur exact match ki ahmiyat kam kar dete hain).
    """
    if not query_tokens:
        return 0.0

    chunk_tokens = _tokenize(chunk_content)
    overlap = len(query_tokens & chunk_tokens)

    return overlap / len(query_tokens)


def rerank_chunks(query: str, chunks: list[Chunk], top_k: int) -> list[Chunk]:
    """
    Vector similarity se aaye candidates ko lexical overlap ke saath
    combine karke re-score karta hai, phir top_k tak trim karta hai.

    NOTE (production upgrade path): Zyada accurate reranking chahiye
    ho to is function ke andar ka logic ek cross-encoder model
    (sentence-transformers 'ms-marco-MiniLM') ya hosted API (Cohere
    Rerank, Jina Reranker) se replace kiya ja sakta hai — function
    ka interface (query, chunks, top_k) -> chunks same rahega,
    isliye query_pipeline.py ko kuch badalna nahi paregi.
    """
    if not chunks:
        return []

    query_tokens = _tokenize(query)
    total = len(chunks)
    scored: list[tuple[float, Chunk]] = []

    for rank, chunk in enumerate(chunks):
        # Vector store se chunks already similarity order mein aate
        # hain (index 0 = sabse close). Us order ko score mein convert
        # karte hain taake lexical overlap ise poori tarah override
        # na kar de.
        vector_rank_score = (total - rank) / total  # 1.0 (best) → ~0 (worst)
        lexical_score = _lexical_overlap_score(query_tokens, chunk.content)

        # Vector similarity ko zyada weight (0.7), lexical overlap
        # ko boost/tie-breaker ke roop mein (0.3)
        combined_score = (0.7 * vector_rank_score) + (0.3 * lexical_score)
        scored.append((combined_score, chunk))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    return [chunk for _, chunk in scored[:top_k]]
