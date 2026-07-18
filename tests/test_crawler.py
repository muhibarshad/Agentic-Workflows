from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.crawler.parser import PageResult, parse_crawl_output
from app.utils.markdown import extract_headings, strip_markdown

# ── Unit tests: parser + utils (no real crawl) ──────────────────────────


def test_strip_markdown_removes_syntax() -> None:
    raw = "# Heading\n**bold** and `code` and [link](http://x.com)"
    result = strip_markdown(raw)
    assert "#" not in result
    assert "**" not in result
    assert "[link]" not in result
    assert "bold" in result
    assert "link" in result


def test_extract_headings() -> None:
    md = "# Title\n## Section One\n### Sub\n## Section Two"
    headings = extract_headings(md)
    assert headings == ["Title", "Section One", "Sub", "Section Two"]


def test_parse_crawl_output_happy_path() -> None:
    """Parser clean markdown + metadata deta hai crawl4ai raw output se."""
    fake_raw = {
        "url": "https://docs.example.com/intro",
        "markdown": "# Introduction\n\nThis is the intro page.",
        "title": "Introduction",
    }
    result: PageResult = parse_crawl_output(fake_raw)
    assert result.url == fake_raw["url"]
    assert result.title == "Introduction"
    assert len(result.markdown) > 0


def test_parse_crawl_output_missing_title_falls_back_to_first_heading() -> None:
    fake_raw = {
        "url": "https://docs.example.com/api",
        "markdown": "## API Reference\n\nEndpoints listed here.",
        "title": None,
    }
    result: PageResult = parse_crawl_output(fake_raw)
    assert result.title == "API Reference"


# ── Integration test: crawl_service mock ───────────────────────────────


@pytest.mark.asyncio
async def test_crawl_service_saves_pages(client, db, user_payload: dict) -> None:
    """
    Real crawl4ai call nahi karte (CI mein network nahi hogi) —
    crawler ko mock karte hain, service + repository logic test karte hain.
    """
    # 1. Signup + login
    await client.post("/api/auth/signup", json=user_payload)
    login = await client.post(
        "/api/auth/login",
        json={"email": user_payload["email"], "password": user_payload["password"]},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Register website via endpoint
    response = await client.post(
        "/api/documents/websites",
        json={"name": "Example Docs", "base_url": "https://docs.example.com"},
        headers=headers,
    )
    assert response.status_code in (200, 201)
    data = response.json()
    website_id = data["id"]
    user_id = data["user_id"]

    # 3. Fake crawl output — real crawl4ai se independent
    fake_pages = [
        {
            "url": "https://docs.example.com/",
            "markdown": "# Home\nWelcome to the docs.",
            "title": "Home",
        }
    ]

    from app.services.crawl_service import CrawlService
    from uuid import UUID

    with patch(
        "app.services.crawl_service.WebsiteLoader.load",
        new_callable=AsyncMock,
        return_value=fake_pages,
    ):
        service = CrawlService(db)
        result = await service.crawl_website(UUID(website_id), UUID(user_id))

    assert result["pages_crawled"] >= 1
