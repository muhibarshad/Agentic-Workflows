from __future__ import annotations

from collections.abc import AsyncIterator

from llama_index.core.llms import ChatMessage, MessageRole

from app.core.logging import get_logger
from app.llm.providers import create_llm

logger = get_logger(__name__)

_llm_instance = None


def get_llm():
    """
    Singleton — Phase 9 ke embedder.py jaisa hi pattern, taake har
    request pe naya LLM client object na banana pare.
    """
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = create_llm()
    return _llm_instance


class LLMClient:
    """
    Poore app ke liye ek hi entry point LLM calls ke liye.
    chat_service (Phase 12) isay use karega — kabhi seedha
    OpenAI/LlamaIndex se baat nahi karega.
    """

    def __init__(self) -> None:
        self.llm = get_llm()

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        """
        Single-turn generation — query pipeline (Phase 11) isay use
        karega: system prompt + RAG-built user prompt (context+question)
        bhej ke final answer lega.
        """
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=system_prompt),
            ChatMessage(role=MessageRole.USER, content=user_prompt),
        ]

        logger.info("Sending request to LLM")

        response = await self.llm.achat(messages)

        return response.message.content or ""

    async def generate_stream(
        self, system_prompt: str, user_prompt: str
    ) -> AsyncIterator[str]:
        """
        Streaming version — abhi ke liye interface complete rakhne ko
        bana diya hai. Future mein chat endpoint ko real-time typing
        effect dene ke liye (SSE) chahiye hoga.
        """
        messages = [
            ChatMessage(role=MessageRole.SYSTEM, content=system_prompt),
            ChatMessage(role=MessageRole.USER, content=user_prompt),
        ]

        response_stream = await self.llm.astream_chat(messages)

        async for chunk in response_stream:
            yield chunk.delta or ""
