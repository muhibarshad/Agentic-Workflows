from typing import Any

from langfuse import Langfuse

from app.observability.tracer import BaseTracer


class LangfuseTracer(BaseTracer):
    """
    Langfuse implementation of BaseTracer.
    Tracks every RAG step: retrieval latency, reranking, LLM call, tokens.
    To swap to OTel: create OTelTracer(BaseTracer) and change setup.py.
    """

    def __init__(self, public_key: str, secret_key: str, host: str) -> None:
        self.client = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            host=host,
        )

    def start_trace(self, name: str, input: dict | None = None) -> Any:
        # One trace = one user query (root level)
        # Use start_observation with as_type='span' as root trace observation
        return self.client.start_observation(
            as_type="span",
            name=name,
            input=input,
            trace_name=name,
        )

    def end_trace(self, trace: Any, output: str | None = None) -> None:
        if hasattr(trace, "update"):
            trace.update(output=output)
        if hasattr(trace, "end"):
            trace.end()
        # Flush sends buffered data to Langfuse immediately
        self.client.flush()

    def start_span(self, trace: Any, name: str, input: dict | None = None) -> Any:
        # One span = one step inside the pipeline (retrieval, rerank, etc.)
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
        if hasattr(span, "update"):
            span.update(output=output, metadata=metadata)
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
        generation = self.client.start_observation(
            as_type="generation",
            name=name,
            model=model,
            input=input_messages,
            output=output,
            usage=usage,
        )
        generation.end()
