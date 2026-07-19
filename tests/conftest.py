from __future__ import annotations

from typing import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app

# In-memory SQLite for tests (PostgreSQL install ki zaroorat nahi)
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="session")
async def engine() -> AsyncGenerator[object, None]:
    eng = create_async_engine(TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """FastAPI test client — real DB session override ke saath."""

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def user_payload() -> dict:
    unique_id = uuid4().hex[:8]
    return {
        "full_name": "Test User",
        "email": f"test-{unique_id}@example.com",
        "password": "SecurePass123",
    }


@pytest.fixture(autouse=True, scope="session")
def disable_huggingface_download():
    """
    Prevents tests from attempting to download sentence-transformer models from HuggingFace,
    which makes the test suite extremely slow or hang completely.
    """
    from unittest.mock import patch

    with patch(
        "app.rag.retrieval.reranker.CrossEncoder",
        side_effect=RuntimeError("Offline mode"),
    ):
        yield
