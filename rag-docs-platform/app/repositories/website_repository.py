from unittest import result
from uuid import UUID

from openai import base_url
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.website import Website


class WebsiteRepository:
    """
    Website model ke DB operations.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, user_id: UUID, name: str, base_url: str) -> Website:
        website = Website(
            user_id=user_id,
            name=name,
            base_url=base_url,
        )

        self.session.add(website)
        await self.session.commit()
        await self.session.refresh(website)

        return website

    async def get_by_id(self, website_id: UUID) -> Website | None:
        result = await self.session.execute(
            select(Website).where(Website.id == website_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_and_user(
        self, website_id: UUID, user_id: UUID
    ) -> Website | None:
        """
        Ownership check ke saath fetch — yeh important hai security
        ke liye. Sirf 'website_id' se fetch karna kaafi nahi, warna
        User A, User B ki website access kar sakta hai agar usay
        sirf ID pata ho. Yeh query dono condition ek saath check
        karti hai, isliye service layer mein extra 'if' nahi likhna
        parega ownership verify karne ke liye.
        """
        result = await self.session.execute(
            select(Website).where(
                Website.id == website_id,
                Website.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self, user_id: UUID, limit: int = 20, offset: int = 0
    ) -> list[Website]:
        """
        Ek user ki saari websites, pagination ke saath.
        """
        result = await self.session.execute(
            select(Website)
            .where(Website.user_id == user_id)
            .order_by(Website.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_by_user(self, user_id: UUID) -> int:
        """
        Total count — pagination response mein 'count' field
        ke liye chahiye (WebsiteListResponse schema mein).
        """
        result = await self.session.execute(
            select(func.count()).select_from(Website).where(
                Website.user_id == user_id
            )
        )
        return result.scalar_one()

    async def update(self, website: Website, **kwargs) -> Website:
        for key, value in kwargs.items():
            if hasattr(website, key):
                setattr(website, key, value)

        await self.session.commit()
        await self.session.refresh(website)

        return website

    async def increment_total_pages(self, website: Website, count: int = 1) -> Website:
        """
        Har baar jab crawler ek naya page save kare, yeh counter
        badhega. Crawl service (Phase 8) isay use karegi.
        """
        website.total_pages += count
        await self.session.commit()
        await self.session.refresh(website)

        return website

    async def delete(self, website: Website) -> None:
        await self.session.delete(website)
        await self.session.commit()
        # app/repositories/website_repository.py mein yeh method add karo:
        
    async def get_by_user_and_base_url( self, user_id: UUID, base_url: str) -> Website | None:
        """
         Check karta hai ke user ne yeh URL pehle se register to nahi kiya.
        """
        result = await self.session.execute(
        select(Website).where(
            Website.user_id == user_id,
            Website.base_url == base_url,
        )
    )
        return result.scalar_one_or_none()

