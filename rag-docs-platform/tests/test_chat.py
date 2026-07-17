from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.prompts.rag_prompt import RetrievedChunk, build_rag_prompt, format_context
from app.prompts.system_prompt import build_system_prompt

# ── Prompt builders (pure functions, no mocking needed) ────────────────


def test_system_prompt_contains_rules() -> None:
    prompt = build_system_prompt()
    assert "ONLY" in prompt
    assert "context" in prompt.lower()


def test_system_prompt_personalized_with_website_name() -> None:
    prompt = build_system_prompt("MyDocs")
    assert "MyDocs" in prompt


def test_build_rag_prompt_with_chunks() -> None:
    chunks = [
        RetrievedChunk(
            content="FastAPI is fast.",
            source_url="https://fastapi.tiangolo.com",
            title="Intro",
        )
    ]
    prompt = build_rag_prompt("What is FastAPI?", chunks)
    assert "FastAPI is fast" in prompt
    assert "What is FastAPI?" in prompt
    assert "fastapi.tiangolo.com" in prompt


def test_build_rag_prompt_no_chunks_gives_fallback() -> None:
    prompt = build_rag_prompt("What is X?", [])
    assert "No relevant documentation" in prompt


def test_format_context_numbers_sources() -> None:
    chunks = [
        RetrievedChunk(content="A", source_url="https://a.com", title="Page A"),
        RetrievedChunk(content="B", source_url="https://b.com", title="Page B"),
    ]
    ctx = format_context(chunks)
    assert "[Source 1:" in ctx
    assert "[Source 2:" in ctx


# ── Chat endpoint (mocked pipeline) ───────────────────────────────────


@pytest.mark.asyncio
async def test_chat_endpoint_returns_answer(client, user_payload: dict) -> None:
    # Setup: signup + login
    await client.post("/api/auth/signup", json=user_payload)
    login = await client.post(
        "/api/auth/login",
        data={
            "username": user_payload["email"],
            "password": user_payload["password"],
        },
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Fake website (direct DB insert bypass karke) — website_repo mock
    fake_website = MagicMock()
    fake_website.id = "00000000-0000-0000-0000-000000000001"
    fake_website.name = "Test Docs"
    fake_website.ingestion_status = "completed"

    fake_result = MagicMock()
    fake_result.answer = "FastAPI is a modern web framework."
    fake_result.retrieved_context = "- https://fastapi.tiangolo.com (chunk #0)"

    with (
        patch(
            "app.services.chat_service.WebsiteRepository.get_by_id_and_user",
            new_callable=AsyncMock,
            return_value=fake_website,
        ),
        patch(
            "app.services.chat_service.QueryPipeline.run",
            new_callable=AsyncMock,
            return_value=fake_result,
        ),
        patch(
            "app.repositories.chat_repository.ChatRepository.create",
            new_callable=AsyncMock,
            return_value=MagicMock(
                id="chat-id-1",
                question="What is FastAPI?",
                answer="FastAPI is a modern web framework.",
                retrieved_context=fake_result.retrieved_context,
            ),
        ),
    ):
        response = await client.post(
            "/api/chat",
            json={
                "website_id": "00000000-0000-0000-0000-000000000001",
                "question": "What is FastAPI?",
            },
            headers=headers,
        )

    assert response.status_code == 201
    data = response.json()
    assert "answer" in data
    assert "FastAPI" in data["answer"]
