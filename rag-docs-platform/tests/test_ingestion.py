from __future__ import annotations


from app.rag.ingestion.chunker import chunk_text
from app.rag.ingestion.cleaner import clean_text
from app.rag.retrieval.reranker import rerank_chunks
from app.utils.tokens import count_tokens, fits_in_context, truncate_to_token_limit

# ── Cleaner ────────────────────────────────────────────────────────────


def test_clean_text_removes_html() -> None:
    raw = "<p>Hello <b>world</b>!</p>"
    result = clean_text(raw)
    assert "<" not in result
    assert "Hello" in result
    assert "world" in result


def test_clean_text_normalizes_whitespace() -> None:
    raw = "Hello    \n\n\n   world"
    result = clean_text(raw)
    assert "  " not in result


# ── Chunker ────────────────────────────────────────────────────────────


def test_chunker_produces_chunks() -> None:
    long_text = "word " * 600  # ~600 words, should produce multiple chunks
    chunks = chunk_text(long_text, chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1


def test_chunker_respects_overlap() -> None:
    text = "alpha beta gamma delta epsilon zeta eta theta iota kappa " * 20
    chunks = chunk_text(text, chunk_size=50, chunk_overlap=10)
    # Overlap hone ki wajah se total characters > original mein se
    # exact check: consecutive chunks mein shared content hona chahiye
    if len(chunks) >= 2:
        end_of_first = chunks[0][-30:]
        start_of_second = chunks[1][:30]
        # Kuch words overlap honge
        words_first = set(end_of_first.split())
        words_second = set(start_of_second.split())
        assert len(words_first & words_second) > 0


# ── Reranker ───────────────────────────────────────────────────────────


class FakeChunk:
    """Real SQLAlchemy Chunk model ki jagah lightweight stub."""

    def __init__(self, content: str, source_url: str = "https://x.com") -> None:
        self.content = content
        self.source_url = source_url
        self.title = None
        self.chunk_index = 0


def test_reranker_returns_top_k() -> None:
    chunks = [FakeChunk(f"content about topic {i}") for i in range(10)]
    result = rerank_chunks("topic 3", chunks, top_k=3)  # type: ignore[arg-type]
    assert len(result) == 3


def test_reranker_empty_input() -> None:
    result = rerank_chunks("anything", [], top_k=5)  # type: ignore[arg-type]
    assert result == []


def test_reranker_prefers_keyword_match() -> None:
    chunks = [
        FakeChunk("This is about elephants and savanna ecosystems"),
        FakeChunk("pgvector enables similarity search in PostgreSQL databases"),
        FakeChunk("FastAPI is a modern Python web framework"),
    ]
    result = rerank_chunks("pgvector PostgreSQL", chunks, top_k=1)  # type: ignore[arg-type]
    assert "pgvector" in result[0].content


# ── Token utils ────────────────────────────────────────────────────────


def test_count_tokens_non_zero() -> None:
    assert count_tokens("Hello world, this is a test sentence.") > 0


def test_fits_in_context_short_text() -> None:
    assert fits_in_context("Short text", max_tokens=8192) is True


def test_fits_in_context_too_long() -> None:
    huge = "token " * 10_000
    assert fits_in_context(huge, max_tokens=100) is False


def test_truncate_to_token_limit() -> None:
    text = "word " * 500
    result = truncate_to_token_limit(text, max_tokens=50)
    assert count_tokens(result) <= 55  # small buffer for tokenizer edge cases
