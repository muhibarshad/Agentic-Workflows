from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID


class BaseTracer(ABC):
    """
    Abstract interface for AI pipeline tracing.
    Tracks latency, token usage, and step-by-step RAG pipeline flow.
    Rest of the app depends on this, not Langfuse directly.
    """

    @abstractmethod
    def start_trace(
        self,
        name: str,
        input: dict | None = None,
        user_id: str | UUID | None = None,
        session_id: str | None = None,
    ) -> Any:
        """
        Start a root trace for one user query.

        Args:
            name: Trace name (e.g. "rag_query")
            input: Trace input dict (e.g. question, website_id)
            user_id: Logged-in user ID (fixes "Unknown" user in dashboard)
            session_id: Conversation/session ID for grouping multiple traces
                        If None, trace won't be associated with a session
        """
        pass

    @abstractmethod
    def end_trace(self, trace: Any, output: str | None = None) -> None:
        """Close the trace after full pipeline completes."""
        pass

    @abstractmethod
    def start_span(self, trace: Any, name: str, input: dict | None = None) -> Any:
        """Start a child span inside a trace (retrieval, reranking, etc.)."""
        pass

    @abstractmethod
    def end_span(
        self,
        span: Any,
        output: dict | None = None,
        metadata: dict | None = None,
    ) -> None:
        """Close a span with its output and optional metadata."""
        pass

    @abstractmethod
    def trace_llm_call(
        self,
        trace: Any,
        name: str,
        model: str,
        input_messages: list,
        output: str,
        usage: dict | None = None,
    ) -> None:
        """Log a single LLM generation — tokens, model, prompt, response."""
        pass

    @abstractmethod
    def score(
        self,
        trace: Any,
        name: str,
        value: float,
        comment: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        """
        Attach a quality/evaluation score to a trace.

        Use cases:
          - User feedback (👍/👎 → 1.0/0.0)
          - Auto-eval results (e.g. relevance=0.85)
          - Human review scores

        Args:
            trace: The trace object returned by start_trace()
            name: Score name (e.g. "relevance", "user_rating", "helpfulness")
            value: Numeric score (typically 0.0 to 1.0 or 0 to 5)
            comment: Optional human-readable explanation for the score
            metadata: Optional extra context (e.g. evaluator name, auto-eval rule used)
        """
        pass
