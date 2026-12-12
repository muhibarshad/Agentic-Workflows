from __future__ import annotations

import os

# The global per-IP limiter would throttle a fast test suite; the login
# throttle (per IP+email) is tested separately.
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "100000")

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


# =====================================================
# AetherOS fixtures
# =====================================================


@pytest.fixture(autouse=True)
def _reset_login_throttle():
    from app.services.security_service import login_throttle

    login_throttle.reset()
    yield
    login_throttle.reset()


async def make_workspace(client: AsyncClient, name: str = "GlowSkincare") -> dict:
    """Signup a fresh user, create a workspace, return auth headers + ids."""
    uid = uuid4().hex[:8]
    email = f"owner-{uid}@example.com"
    resp = await client.post(
        "/api/auth/signup",
        json={"full_name": "Owner", "email": email, "password": "SecurePass123"},
    )
    assert resp.status_code == 201, resp.text
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    ws = await client.post(
        "/api/workspaces",
        json={"name": name, "slug": f"{name.lower()}-{uid}"},
        headers=headers,
    )
    assert ws.status_code == 201, ws.text
    return {
        "headers": headers,
        "workspace_id": ws.json()["id"],
        "email": email,
        "refresh_token": resp.json().get("refresh_token"),
    }


GLOW_PRODUCTS = [
    {
        "name": "Vitamin C Serum",
        "sku": "GLW-VCS",
        "category": "serum",
        "price": "2800",
        "cost": "950",
        "stock_quantity": 240,
        "reorder_level": 30,
    },
    {
        "name": "Hyaluronic Moisturizer",
        "sku": "GLW-HYM",
        "category": "moisturizer",
        "price": "2200",
        "cost": "800",
        "stock_quantity": 150,
        "reorder_level": 25,
    },
    {
        "name": "Sunscreen SPF 50",
        "sku": "GLW-SPF",
        "category": "sunscreen",
        "price": "1800",
        "cost": "700",
        "stock_quantity": 5,
        "reorder_level": 40,
    },
]


async def onboard_glow(client: AsyncClient, headers: dict) -> None:
    steps = [
        (
            "identity",
            {
                "business_name": "GlowSkincare",
                "industry": "beauty",
                "city": "Lahore",
                "country": "Pakistan",
                "currency": "PKR",
            },
        ),
        ("products", {"products": GLOW_PRODUCTS}),
        (
            "customers",
            {
                "target_market": "Skincare buyers 18-35",
                "geography": ["Lahore"],
                "segments": [
                    {
                        "name": "Young Professionals",
                        "geography": "Lahore",
                        "preferred_channels": ["instagram", "whatsapp"],
                    }
                ],
            },
        ),
        (
            "policies",
            {
                "refund_policy": "Unopened items can be returned within 7 days.",
                "max_discount_percent": 20,
            },
        ),
        ("integrations", {}),
        ("goals", {"monthly_revenue_target": "500000"}),
    ]
    for step, body in steps:
        r = await client.put(f"/api/onboarding/{step}", json=body, headers=headers)
        assert r.status_code == 200, (step, r.text)


@pytest_asyncio.fixture
async def owner(client: AsyncClient) -> dict:
    return await make_workspace(client)


@pytest_asyncio.fixture
async def glow(client: AsyncClient) -> dict:
    ws = await make_workspace(client)
    await onboard_glow(client, ws["headers"])
    return ws
