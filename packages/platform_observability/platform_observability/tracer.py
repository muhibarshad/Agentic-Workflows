from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID


class BaseTracer(ABC):
    """
    Abstract interface for AI pipeline tracing.
    Tracks latency, token usage, and step-by-step pipeline flow.
    Rest of each service depends on this, not Langfuse directly.
    """

    @abstractmethod
    def start_trace(
        self,
        name: str,
        input: dict | None = None,
        user_id: str | UUID | None = None,
        session_id: str | None = None,
    ) -> Any:
        """Start a root trace for one user request / query."""
        pass

    @abstractmethod
    def end_trace(self, trace: Any, output: str | None = None) -> None:
        """Close the trace after the full pipeline completes."""
        pass

    @abstractmethod
    def start_span(self, trace: Any, name: str, input: dict | None = None) -> Any:
        """Start a child span inside a trace."""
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
        """Attach a quality/evaluation score to a trace."""
        pass

    def flush(self) -> None:
        """Flush buffered events. Default no-op; providers may override."""
        return None
