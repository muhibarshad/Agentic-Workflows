from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RetrievedChunk:
    """
    Retriever (Phase 11) se aane wala lightweight format. Retriever
    PgVectorStore se Chunk (SQLAlchemy) objects layega aur unhe is
    dataclass mein convert karega — taake prompt-building logic
    kabhi seedha DB model se coupled na ho.
    """

    content: str
    source_url: str
    title: str | None = None


CONTEXT_BLOCK_TEMPLATE = """[Source {index}: {title}]
URL: {url}
{content}"""


RAG_USER_PROMPT_TEMPLATE = """Context from the documentation:
---------------------
{context}
---------------------

Using only the context above, answer the following question.
If the context doesn't contain the answer, say you don't have
enough information in the documentation to answer.

Question: {question}
Answer:"""


def format_context(chunks: list[RetrievedChunk]) -> str:
    """
    Retrieved chunks ko ek numbered, readable context block mein
    combine karta hai — har chunk apna source URL/title saath
    carry karta hai, taake LLM apne answer mein source cite kar sake.
    """
    blocks = []

    for idx, chunk in enumerate(chunks, start=1):
        block = CONTEXT_BLOCK_TEMPLATE.format(
            index=idx,
            title=chunk.title or "Untitled page",
            url=chunk.source_url,
            content=chunk.content.strip(),
        )
        blocks.append(block)

    return "\n\n".join(blocks)


def build_rag_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    """
    Final user-turn prompt banata hai jo LLMClient.generate() ko jayega.

    Agar koi chunk retrieve na hua ho (empty context), LLM ko saaf
    saaf bata dete hain ke koi context nahi mila — taake wo khud
    apni training knowledge se jawab banane ki koshish na kare
    (yeh sabse common jagah hai jahan RAG bots hallucinate karte hain).
    """
    if not chunks:
        context = "(No relevant documentation was found for this question.)"
    else:
        context = format_context(chunks)

    return RAG_USER_PROMPT_TEMPLATE.format(context=context, question=question)
