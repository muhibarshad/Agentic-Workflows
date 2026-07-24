from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.logging import get_logger
from app.llm.llm_client import LLMClient
from app.observability import get_error_tracker, get_tracer
from app.prompts.rag_prompt import RetrievedChunk, build_rag_prompt
from app.prompts.system_prompt import build_system_prompt
from app.rag.retrieval.reranker import async_rerank_chunks
from app.rag.retrieval.retriever import Retriever

logger = get_logger(__name__)


@dataclass
class QueryResult:
    """
    Query pipeline ka final output — chat_service isay seedha
    DB (Chat model) mein save karega.
    """

    answer: str
    retrieved_context: str


class QueryPipeline:
    """
    Poora RAG query flow ek jagah: retrieve -> rerank -> prompt build
    -> LLM call. chat_service sirf isay call karega, RAG ki koi bhi
    internal machinery service layer mein leak nahi hogi.
    """

    def __init__(self, db: AsyncSession):
        self.retriever = Retriever(db)
        self.llm_client = LLMClient()

    async def run(
        self,
        question: str,
        website_id: UUID,
        website_name: str | None = None,
        user_id: UUID | None = None,
        session_id: str | None = None,
    ) -> QueryResult:
        logger.debug("QueryPipeline.run() called — checking for tracer...")
        tracer = get_tracer()
        tracker = get_error_tracker()
        logger.debug(
            f"get_tracer() returned: {type(tracer).__name__ if tracer else None}"
        )

        # Root trace start — ek user query = ek trace
        trace = None
        if tracer:
            try:
                truncated_question = (
                    question[:80] + "..." if len(question) > 80 else question
                )
                logger.debug(
                    f"Starting Langfuse trace for question: {truncated_question}"
                )
                trace = tracer.start_trace(
                    name="rag_query",
                    input={
                        "question": question,
                        "website_id": str(website_id),
                    },
                    user_id=user_id,
                    session_id=session_id,
                )
                logger.debug("Trace started successfully")
            except Exception as e:
                logger.error(f"Failed to start Langfuse trace: {e}", exc_info=True)
                # If tracing fails, continue without it
                trace = None

        try:
            # ── Retrieval span ──
            retrieval_span = None
            if tracer and trace:
                try:
                    retrieval_span = tracer.start_span(
                        trace, "retrieval", input={"query": question}
                    )
                except Exception:
                    retrieval_span = None

            candidates = await self.retriever.retrieve(question, website_id)

            if tracer and retrieval_span:
                try:
                    tracer.end_span(
                        retrieval_span, output={"chunks_retrieved": len(candidates)}
                    )
                except Exception:
                    pass

            # ── Reranking span ──
            rerank_span = None
            if tracer and trace:
                try:
                    rerank_span = tracer.start_span(trace, "reranking")
                except Exception:
                    rerank_span = None

            top_chunks = await async_rerank_chunks(
                question, candidates, top_k=settings.top_k
            )

            if tracer and rerank_span:
                try:
                    tracer.end_span(
                        rerank_span, output={"chunks_after_rerank": len(top_chunks)}
                    )
                except Exception:
                    pass

            # 3. Prompt build
            retrieved_chunks = [
                RetrievedChunk(
                    content=chunk.content,
                    source_url=chunk.source_url,
                    title=chunk.title,
                )
                for chunk in top_chunks
            ]

            system_prompt = build_system_prompt(website_name)
            user_prompt = build_rag_prompt(question, retrieved_chunks)

            # 4. LLM call
            answer = await self.llm_client.generate(system_prompt, user_prompt)

            if tracer and trace:
                try:
                    tracer.trace_llm_call(
                        trace=trace,
                        name="llm_response",
                        model=settings.llm_model,
                        input_messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        output=answer,
                        usage={},
                    )
                    tracer.end_trace(trace, output=answer)
                except Exception:
                    pass

            context_summary = self._build_context_summary(top_chunks)

            logger.info(f"Query answered using {len(top_chunks)} chunks")

            return QueryResult(answer=answer, retrieved_context=context_summary)

        except Exception as e:
            if tracker:
                try:
                    tracker.capture_exception(e)
                except Exception:
                    # If error tracking fails, just continue
                    pass
            raise

    @staticmethod
    def _build_context_summary(chunks: list) -> str:
        """
        Chat history (retrieved_context field) ke liye ek readable
        summary — transparency ke liye ke answer kin sources se bana.
        """
        if not chunks:
            return "No relevant chunks were retrieved."

        lines = [
            f"- {chunk.source_url} (chunk #{chunk.chunk_index})" for chunk in chunks
        ]
        return "\n".join(lines)
