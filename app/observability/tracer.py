from abc import ABC, abstractmethod
from typing import Any


class BaseTracer(ABC):
    """
    Abstract interface for AI pipeline tracing.
    Tracks latency, token usage, and step-by-step RAG pipeline flow.
    Rest of the app depends on this, not Langfuse directly.
    """

    @abstractmethod
    def start_trace(self, name: str, input: dict | None = None) -> Any:
        """Start a root trace for one user query."""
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
