from __future__ import annotations

import asyncio
from functools import lru_cache

from sentence_transformers import CrossEncoder

from app.config import settings
from app.core.logging import get_logger
from app.models.chunk import Chunk
from app.rag.retrieval import algorithm_ranker

logger = get_logger(__name__)

# ── Model choice ───────────────────────────────────────────────────────
# bge-reranker-base   → 270MB, fast, production default       ✅ use this
# bge-reranker-large  → 560MB, more accurate, slower          (upgrade path)
# bge-reranker-v2-m3  → multilingual, if docs are mixed-lang  (upgrade path)
_MODEL_NAME = "BAAI/bge-reranker-base"


@lru_cache(maxsize=1)
def _get_reranker() -> CrossEncoder | None:
    """
    Singleton — model ek baar load hota hai process lifetime mein.
    CrossEncoder load karna ~2-5s leti hai first time (weights disk
    se memory mein load hoti hain). Har request pe yeh karna
    unacceptable latency hai — isliye lru_cache se permanently cache.

    device auto-detect: CUDA available hai to GPU, warna CPU.
    """
    if not settings.use_hf_reranker:
        logger.info("USE_HF_RERANKER is False — skipping HF model load")
        return None
    logger.info(f"Loading BGE reranker model: {_MODEL_NAME}")
    try:
        reranker = CrossEncoder(
            _MODEL_NAME,
            max_length=512,  # BGE hard limit — longer chunks yahan truncate honge
            # isliye chunker ka chunk_size <= 400 tokens rakhna
            # (512 tokens = ~400 words = safe zone)
        )
        logger.info("BGE reranker loaded successfully")
        return reranker
    except Exception:
        # HuggingFace/transformers errors (rate limits, offline) should not
        # break test-suite or app startup. Fall back to a very small
        # heuristic-based reranker.
        logger.warning(
            "Failed to load CrossEncoder reranker, falling back to simple heuristic"
        )
        return None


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

    if not settings.use_hf_reranker:
        logger.info("USE_HF_RERANKER is False — using algorithmic reranker")
        return algorithm_ranker.rerank_chunks(query, chunks, top_k)

    reranker = _get_reranker()

    # If the heavy CrossEncoder model couldn't be loaded (e.g., offline
    # environment, HF rate limits during CI), fall back to a simple
    # keyword-frequency heuristic so tests can run deterministically.
    if reranker is None:
        # Fall back to the existing algorithmic reranker to avoid duplicating
        # heuristic logic here. `algorithm_ranker.rerank_chunks` implements a
        # lexical-overlap + vector-rank combination suitable as a fallback.
        logger.info("CrossEncoder unavailable — using algorithmic reranker fallback")
        return algorithm_ranker.rerank_chunks(query, chunks, top_k)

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


def rerank_chunks(query: str, chunks: list[Chunk], top_k: int) -> list[Chunk]:
    """
    Synchronous API for reranking used by unit tests and simple callers.

    This directly runs the blocking CrossEncoder prediction on the
    calling thread. Tests expect a plain, non-awaitable function, so
    we provide this synchronous wrapper.
    """
    return _rerank_sync(query, chunks, top_k)


async def async_rerank_chunks(
    query: str,
    chunks: list[Chunk],
    top_k: int,
) -> list[Chunk]:
    """
    Async wrapper — use this from async codepaths to avoid blocking the
    event loop. It schedules the CPU-bound work in the default
    ThreadPoolExecutor.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,  # default thread pool
        _rerank_sync,  # sync function
        query,
        chunks,
        top_k,
    )
