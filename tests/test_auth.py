from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_signup(client: AsyncClient, user_payload: dict) -> None:
    response = await client.post("/api/auth/signup", json=user_payload)
    assert response.status_code == 201
    data = response.json()
    # Signup ab token return karta hai like login
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == user_payload["email"]
    assert "id" in data["user"]
    # Password hash kabhi response mein nahi aana chahiye
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]


@pytest.mark.asyncio
async def test_signup_duplicate_email(client: AsyncClient, user_payload: dict) -> None:
    await client.post("/api/auth/signup", json=user_payload)
    response = await client.post("/api/auth/signup", json=user_payload)
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, user_payload: dict) -> None:
    await client.post("/api/auth/signup", json=user_payload)
    response = await client.post(
        "/api/auth/login",
        json={"email": user_payload["email"], "password": user_payload["password"]},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, user_payload: dict) -> None:
    await client.post("/api/auth/signup", json=user_payload)
    response = await client.post(
        "/api/auth/login",
        json={"email": user_payload["email"], "password": "WrongPass"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_route_without_token(client: AsyncClient) -> None:
    response = await client.get("/api/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_current_user(client: AsyncClient, user_payload: dict) -> None:
    await client.post("/api/auth/signup", json=user_payload)
    login = await client.post(
        "/api/auth/login",
        json={"email": user_payload["email"], "password": user_payload["password"]},
    )
    token = login.json()["access_token"]
    response = await client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == user_payload["email"]
