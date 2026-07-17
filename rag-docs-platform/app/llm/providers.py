from __future__ import annotations

from enum import Enum

from llama_index.core.llms import LLM
from llama_index.llms.openai import OpenAI

from app.config import settings
from app.core.exceptions import ExternalServiceError


class LLMProvider(str, Enum):
    """
    Supported providers ki list. Naya provider add karna ho
    (Anthropic, Groq, wagera) to bas yahan ek entry aur create_llm()
    mein ek 'elif' add karna hoga.
    """

    OPENAI = "openai"
    # ANTHROPIC = "anthropic"  # future
    # GROQ = "groq"            # future


def create_llm(provider: str | None = None, model: str | None = None) -> LLM:
    """
    Factory function — settings (ya explicit override) ke hisaab se
    sahi LlamaIndex LLM object return karta hai.

    Har provider ka apna LlamaIndex class hota hai (OpenAI, Anthropic,
    Groq...), lekin sabka interface same hota hai (.chat, .achat,
    .stream_chat) — isliye is function ke bahar koi bhi code kabhi
    provider-specific detail nahi janta.
    """
    provider_name = (provider or settings.llm_provider).lower()
    model_name = model or settings.llm_model

    if provider_name == LLMProvider.OPENAI.value:
        return OpenAI(
            model=model_name,
            api_key=settings.openai_api_key,
            temperature=0.2,  # RAG ke liye low rakha hai — factual,
                               # kam "creative" answers chahiye
        )

    raise ExternalServiceError(f"Unsupported LLM provider: {provider_name}")