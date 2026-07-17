from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.rag.pipelines.ingestion_pipeline import IngestionPipeline
from app.repositories.page_repository import PageRepository
from app.repositories.website_repository import WebsiteRepository
from app.schemas.website import WebsiteResponse

logger = get_logger(__name__)


class IngestionService:
    """
    Ingestion pipeline ko trigger karta hai aur website ka
    ingestion_status track karta hai — taake frontend ko pata
    chal sake ke embedding process chal raha hai, complete
    hua, ya fail hua.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.website_repo = WebsiteRepository(db)
        self.page_repo = PageRepository(db)

    async def ingest_website(self, website_id: UUID, user_id: UUID) -> WebsiteResponse:
        website = await self.website_repo.get_by_id_and_user(website_id, user_id)
        if website is None:
            raise NotFoundError("Website not found")

        pages = await self.page_repo.list_by_website(website_id, limit=1000, offset=0)
        if not pages:
            raise NotFoundError(
                "No crawled pages found for this website — crawl it first"
            )

        await self.website_repo.update(website, ingestion_status="processing")

        try:
            pipeline = IngestionPipeline(self.db)
            total_chunks = await pipeline.ingest_pages(pages)

            await self.website_repo.update(website, ingestion_status="completed")

            logger.info(
                f"Ingestion complete for website {website_id}: "
                f"{len(pages)} pages, {total_chunks} chunks"
            )

        except Exception:
            await self.website_repo.update(website, ingestion_status="failed")
            logger.error(f"Ingestion failed for website {website_id}", exc_info=True)
            raise

        refreshed = await self.website_repo.get_by_id(website_id)
        return WebsiteResponse.model_validate(refreshed)
