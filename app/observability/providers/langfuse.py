from typing import Any
from uuid import UUID

from langfuse import Langfuse

from app.observability.tracer import BaseTracer


class LangfuseTracer(BaseTracer):
    """
    Langfuse implementation of BaseTracer.
    Tracks every RAG step: retrieval latency, reranking, LLM call, tokens.
    To swap to OTel: create OTelTracer(BaseTracer) and change setup.py.
    """

    def __init__(
        self,
        public_key: str,
        secret_key: str,
        host: str,
        environment: str | None = None,
        release: str | None = None,
    ) -> None:
        self.client = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            host=host,
            environment=environment,
            release=release,
        )

    def start_trace(
        self,
        name: str,
        input: dict | None = None,
        user_id: str | UUID | None = None,
        session_id: str | None = None,
    ) -> Any:
        # One trace = one user query (root level)
        # Use start_observation with as_type="span" as root trace observation
        obs = self.client.start_observation(
            as_type="span",
            name=name,
            input=input,
        )
        # Set trace-level input
        if hasattr(obs, "set_trace_io"):
            obs.set_trace_io(input=input)

        # 🔧 SDK v4: Propagate user_id, session_id to ALL child observations
        # (This is how Langfuse v4 associates users/sessions with traces)
        propagate_kwargs: dict[str, Any] = {}
        if user_id is not None:
            propagate_kwargs["user_id"] = str(user_id)
        if session_id is not None:
            propagate_kwargs["session_id"] = session_id
        if propagate_kwargs and hasattr(obs, "propagate_attributes"):
            obs.propagate_attributes(**propagate_kwargs)

        return obs

    def end_trace(self, trace: Any, output: str | None = None) -> None:
        # Set trace-level output
        if hasattr(trace, "set_trace_io"):
            trace.set_trace_io(output=output)
        # End the root span
        if hasattr(trace, "end"):
            trace.end()
        # Flush sends buffered data to Langfuse immediately
        self.client.flush()

    def start_span(self, trace: Any, name: str, input: dict | None = None) -> Any:
        # One span = one step inside the pipeline (retrieval, rerank, etc.)
        # The 'trace' is already a LangfuseSpan; it manages context propagation
        return self.client.start_observation(
            as_type="span",
            name=name,
            input=input,
        )

    def end_span(
        self,
        span: Any,
        output: dict | None = None,
        metadata: dict | None = None,
    ) -> None:
        # Update the span with output/metadata first
        if hasattr(span, "update"):
            update_kwargs = {}
            if output is not None:
                update_kwargs["output"] = output
            if metadata is not None:
                update_kwargs["metadata"] = metadata
            if update_kwargs:
                span.update(**update_kwargs)
        # End the span
        if hasattr(span, "end"):
            span.end()

    def trace_llm_call(
        self,
        trace: Any,
        name: str,
        model: str,
        input_messages: list,
        output: str,
        usage: dict | None = None,
    ) -> None:
        # "generation" is Langfuse's special type for LLM calls
        # Shows token cost + latency separately in dashboard
        generation_kwargs = {
            "as_type": "generation",
            "name": name,
            "model": model,
            "input": input_messages,
            "output": output,
        }

        if usage:
            generation_kwargs["metadata"] = {"usage": usage}

        generation = self.client.start_observation(**generation_kwargs)
        generation.end()

    def score(
        self,
        trace: Any,
        name: str,
        value: float,
        comment: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        """
        Attach a quality/evaluation score to the trace via score_trace().
        """
        if trace is None:
            return

        score_kwargs: dict[str, Any] = {
            "name": name,
            "value": value,
        }
        if comment is not None:
            score_kwargs["comment"] = comment
        if metadata is not None:
            score_kwargs["metadata"] = metadata

        if hasattr(trace, "score_trace"):
            trace.score_trace(**score_kwargs)
        elif hasattr(trace, "score"):
            trace.score(**score_kwargs)
