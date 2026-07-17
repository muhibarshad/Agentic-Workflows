from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DbSession
from app.repositories.page_repository import PageRepository
from app.schemas.page import PageListResponse, PageResponse
from app.schemas.website import (
    WebsiteCreateRequest,
    WebsiteListResponse,
    WebsiteResponse,
)
from app.services.crawl_service import CrawlService
from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.post(
    "/websites",
    response_model=WebsiteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a website and crawl it",
)
async def create_website(
    data: WebsiteCreateRequest, current_user: CurrentUser, db: DbSession
) -> WebsiteResponse:
    service = CrawlService(db)
    return await service.create_and_crawl_website(current_user.id, data)


@router.get(
    "/websites",
    response_model=WebsiteListResponse,
    summary="List all websites for the current user",
)
async def list_websites(
    current_user: CurrentUser, db: DbSession
) -> WebsiteListResponse:
    service = CrawlService(db)
    return await service.list_user_websites(current_user.id)


@router.get(
    "/websites/{website_id}",
    response_model=WebsiteResponse,
    summary="Get a single website",
)
async def get_website(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> WebsiteResponse:
    service = CrawlService(db)
    return await service.get_website(website_id, current_user.id)


@router.post(
    "/websites/{website_id}/recrawl",
    response_model=WebsiteResponse,
    summary="Re-crawl an existing website",
)
async def recrawl_website(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> WebsiteResponse:
    service = CrawlService(db)
    return await service.recrawl_website(website_id, current_user.id)


@router.get(
    "/websites/{website_id}/pages",
    response_model=PageListResponse,
    summary="List crawled pages for a website",
)
async def list_pages(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> PageListResponse:
    # Pehle ownership verify karo — get_website NotFoundError raise
    # karega agar yeh user is website ka owner nahi hai. Isse koi
    # bhi user random UUID guess karke doosre ki pages nahi dekh sakta.
    service = CrawlService(db)
    await service.get_website(website_id, current_user.id)

    page_repo = PageRepository(db)
    pages = await page_repo.list_by_website(website_id, limit=100, offset=0)

    return PageListResponse(
        items=[PageResponse.model_validate(p) for p in pages],
        count=len(pages),
    )


@router.post(
    "/websites/{website_id}/ingest",
    response_model=WebsiteResponse,
    summary="Run the RAG ingestion pipeline for a website's crawled pages",
)
async def ingest_website(
    website_id: UUID, current_user: CurrentUser, db: DbSession
) -> WebsiteResponse:
    service = IngestionService(db)
    return await service.ingest_website(website_id, current_user.id)
