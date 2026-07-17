from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DuplicateError, NotFoundError
from app.core.logging import get_logger
from app.loaders.website_loader import WebsiteLoader
from app.repositories.page_repository import PageRepository
from app.repositories.website_repository import WebsiteRepository
from app.schemas.website import (
    WebsiteCreateRequest,
    WebsiteListResponse,
    WebsiteResponse,
)

logger = get_logger(__name__)


class CrawlService:
    """
    Website registration + crawling + page persistence ka
    poora flow yahan orchestrate hota hai.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.website_repo = WebsiteRepository(db)
        self.page_repo = PageRepository(db)
        self.loader = WebsiteLoader()

    async def create_and_crawl_website(
        self, user_id: UUID, data: WebsiteCreateRequest
    ) -> WebsiteResponse:
        """
        1. Duplicate URL check (isi user ki websites mein)
        2. Website record DB mein banao
        3. Crawl karo (yeh slow step hai — network + browser)
        4. Har page ko upsert karo, naye pages count karo
        5. Website ka total_pages counter update karke fresh data return karo

        NOTE (production consideration): Abhi yeh poora flow synchronous
        hai — matlab HTTP request tab tak wait karegi jab tak poora
        website crawl na ho jaye. Chhoti sites (few pages) ke liye theek
        hai, lekin bari websites ke liye yeh request timeout kar sakti
        hai. Production mein isay background job (Celery/arq/BackgroundTasks)
        mein move karna chahiye — abhi seekhne ke liye synchronous rakha
        hai taake flow samajhna aasan rahe.
        """
        existing = await self.website_repo.get_by_user_and_base_url(
            user_id, str(data.base_url)
        )
        if existing is not None:
            raise DuplicateError("This website is already registered")

        website = await self.website_repo.create(
            user_id=user_id,
            name=data.name,
            base_url=str(data.base_url),
        )

        logger.info(f"Website registered: {website.id} ({website.base_url})")

        await self._crawl_and_store(website_id=website.id, base_url=website.base_url)

        refreshed = await self.website_repo.get_by_id(website.id)
        return WebsiteResponse.model_validate(refreshed)

    async def recrawl_website(self, website_id: UUID, user_id: UUID) -> WebsiteResponse:
        """
        Existing (already registered) website ko dobara crawl karna —
        jab user content refresh karna chahe. Ownership check
        get_by_id_and_user() se hota hai, taake koi aur user ki
        website recrawl na kar sake.
        """
        website = await self.website_repo.get_by_id_and_user(website_id, user_id)

        if website is None:
            raise NotFoundError("Website not found")

        await self._crawl_and_store(website_id=website.id, base_url=website.base_url)

        refreshed = await self.website_repo.get_by_id(website.id)
        return WebsiteResponse.model_validate(refreshed)

    async def _crawl_and_store(self, website_id: UUID, base_url: str) -> None:
        """
        Private helper — actual crawl + page persistence logic.
        create_and_crawl_website() aur recrawl_website() dono isay
        use karte hain, taake logic duplicate na ho.
        """
        parsed_pages = await self.loader.load(base_url)

        def _page_value(page, name: str):
            if isinstance(page, dict):
                return page.get(name)
            return getattr(page, name)

        def _content_hash(page) -> str:
            value = _page_value(page, "content_hash")
            if value:
                return value
            import hashlib

            markdown = _page_value(page, "markdown") or ""
            return hashlib.sha256(str(markdown).encode("utf-8")).hexdigest()

        new_pages_count = 0

        for page in parsed_pages:
            _, was_created = await self.page_repo.upsert(
                website_id=website_id,
                url=_page_value(page, "url"),
                title=_page_value(page, "title"),
                markdown=_page_value(page, "markdown"),
                content_hash=_content_hash(page),
            )
            if was_created:
                new_pages_count += 1

        if new_pages_count > 0:
            website = await self.website_repo.get_by_id(website_id)
            if website is not None:
                await self.website_repo.increment_total_pages(
                    website, count=new_pages_count
                )

        logger.info(
            f"Crawl complete for website {website_id}: "
            f"{len(parsed_pages)} pages processed, {new_pages_count} new"
        )
        # CrawlService class ke andar yeh 2 methods add karo:

    async def list_user_websites(self, user_id: UUID) -> WebsiteListResponse:
        websites = await self.website_repo.list_by_user(user_id)
        return WebsiteListResponse(
            items=[WebsiteResponse.model_validate(w) for w in websites],
            count=await self.website_repo.count_by_user(user_id),
        )

    async def get_website(self, website_id: UUID, user_id: UUID) -> WebsiteResponse:
        website = await self.website_repo.get_by_id_and_user(website_id, user_id)
        if website is None:
            raise NotFoundError("Website not found")
        return WebsiteResponse.model_validate(website)
