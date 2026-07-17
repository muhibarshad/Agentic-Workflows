from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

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
        json={"email": user_payload["email"], "password": user_payload["password"]},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Fake website (direct DB insert bypass karke) — website_repo mock
    website_id = uuid4()
    chat_id = uuid4()
    fake_website = SimpleNamespace(
        id=website_id,
        name="Test Docs",
        ingestion_status="completed",
    )

    fake_result = SimpleNamespace(
        answer="FastAPI is a modern web framework.",
        retrieved_context="- https://fastapi.tiangolo.com (chunk #0)",
    )

    fake_chat = SimpleNamespace(
        id=chat_id,
        user_id=uuid4(),
        website_id=website_id,
        question="What is FastAPI?",
        answer="FastAPI is a modern web framework.",
        retrieved_context=fake_result.retrieved_context,
        created_at=datetime.now(timezone.utc),
    )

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
            return_value=fake_chat,
        ),
    ):
        response = await client.post(
            "/api/chat",
            json={
                "website_id": str(website_id),
                "question": "What is FastAPI?",
            },
            headers=headers,
        )

    assert response.status_code == 201
    data = response.json()
    assert "answer" in data
    assert "FastAPI" in data["answer"]
