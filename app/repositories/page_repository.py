from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.page import Page


class PageRepository:
    """
    Page model ke DB operations. crawl_service isay use karega
    har crawled page ko save/update karne ke liye.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        website_id: UUID,
        url: str,
        title: str | None,
        markdown: str,
        content_hash: str,
    ) -> Page:
        page = Page(
            website_id=website_id,
            url=url,
            title=title,
            markdown=markdown,
            content_hash=content_hash,
        )

        self.session.add(page)
        await self.session.commit()
        await self.session.refresh(page)

        return page

    async def get_by_url(self, website_id: UUID, url: str) -> Page | None:
        result = await self.session.execute(
            select(Page).where(
                Page.website_id == website_id,
                Page.url == url,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, page_id: UUID) -> Page | None:
        result = await self.session.execute(select(Page).where(Page.id == page_id))
        return result.scalar_one_or_none()

    async def list_by_website(
        self, website_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[Page]:
        result = await self.session.execute(
            select(Page)
            .where(Page.website_id == website_id)
            .order_by(Page.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_by_website(self, website_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Page).where(Page.website_id == website_id)
        )
        return result.scalar_one()

    async def upsert(
        self,
        website_id: UUID,
        url: str,
        title: str | None,
        markdown: str,
        content_hash: str,
    ) -> tuple[Page, bool]:
        """
        Yeh method crawl_service ka main workhorse hai:
        - Page pehle se nahi hai → create karo (was_created=True)
        - Page hai lekin content same hai (hash match) → kuch mat karo,
          DB write bachao (was_created=False)
        - Page hai aur content badal gaya hai → update karo
          (was_created=False, lekin content refresh hua)

        Returns: (page, was_created) — was_created ka use crawl_service
        mein total_pages counter sirf naye pages ke liye badhane mein hoga.
        """
        existing = await self.get_by_url(website_id, url)

        if existing is None:
            page = await self.create(website_id, url, title, markdown, content_hash)
            return page, True

        if existing.content_hash == content_hash:
            # Content nahi badla — kuch bhi update mat karo
            return existing, False

        existing.title = title
        existing.markdown = markdown
        existing.content_hash = content_hash
        existing.last_crawled_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(existing)

        return existing, False

    async def delete(self, page: Page) -> None:
        await self.session.delete(page)
        await self.session.commit()
