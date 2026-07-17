from __future__ import annotations

import asyncio
from functools import lru_cache

from sentence_transformers import CrossEncoder

from app.core.logging import get_logger
from app.models.chunk import Chunk

logger = get_logger(__name__)

# ── Model choice ───────────────────────────────────────────────────────
# bge-reranker-base   → 270MB, fast, production default       ✅ use this
# bge-reranker-large  → 560MB, more accurate, slower          (upgrade path)
# bge-reranker-v2-m3  → multilingual, if docs are mixed-lang  (upgrade path)
_MODEL_NAME = "BAAI/bge-reranker-base"


@lru_cache(maxsize=1)
def _get_reranker() -> CrossEncoder:
    """
    Singleton — model ek baar load hota hai process lifetime mein.
    CrossEncoder load karna ~2-5s leti hai first time (weights disk
    se memory mein load hoti hain). Har request pe yeh karna
    unacceptable latency hai — isliye lru_cache se permanently cache.

    device auto-detect: CUDA available hai to GPU, warna CPU.
    """
    logger.info(f"Loading BGE reranker model: {_MODEL_NAME}")
    reranker = CrossEncoder(
        _MODEL_NAME,
        max_length=512,  # BGE hard limit — longer chunks yahan truncate honge
        # isliye chunker ka chunk_size <= 400 tokens rakhna
        # (512 tokens = ~400 words = safe zone)
    )
    logger.info("BGE reranker loaded successfully")
    return reranker


def _rerank_sync(query: str, chunks: list[Chunk], top_k: int) -> list[Chunk]:
    """
    Blocking sync implementation — CrossEncoder.predict() CPU-bound
    hai (ya GPU-bound), isliye yeh directly async event loop mein
    nahi chalana chahiye.

    CrossEncoder kya karta hai internally:
    - [query, chunk] pair ko ek saath encode karta hai (sirf ek BERT
      forward pass) — isliye yeh bi-encoder (embeddings) se zyada
      accurate hai: query aur document ke beech interaction explicitly
      model kiya jata hai, separately nahi.
    - Output: scalar relevance score per pair (higher = more relevant)
    - Sorting: descending score order mein, phir top_k slice.
    """
    if not chunks:
        return []

    reranker = _get_reranker()

    # CrossEncoder expect karta hai list of [query, document] pairs
    pairs = [[query, chunk.content] for chunk in chunks]

    # predict() → list[float], same order as pairs
    scores: list[float] = reranker.predict(pairs, show_progress_bar=False)

    scored = sorted(
        zip(scores, chunks),
        key=lambda pair: pair[0],
        reverse=True,
    )

    logger.info(
        f"Reranked {len(chunks)} candidates → top {top_k} selected "
        f"(top score: {scored[0][0]:.4f})"
    )

    return [chunk for _, chunk in scored[:top_k]]


async def rerank_chunks(
    query: str,
    chunks: list[Chunk],
    top_k: int,
) -> list[Chunk]:
    """
    Async wrapper — FastAPI ka event loop block na ho isliye
    CPU-bound reranking ko thread pool mein bhejte hain.

    run_in_executor(None, ...) = default ThreadPoolExecutor use karo.
    Yeh asyncio ka standard pattern hai sync/blocking code ko async
    context mein safely chalane ke liye.

    query_pipeline.py mein: await rerank_chunks(...)
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,  # default thread pool
        _rerank_sync,  # sync function
        query,
        chunks,
        top_k,
    )
