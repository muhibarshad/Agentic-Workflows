"""
BusinessProfile repository — persistence for business identity data.

Har query hamesha workspace_id se scoped hai — yeh multi-tenancy ka
pehla rule hai: koi bhi data access bina tenant context ke nahi hona chahiye.

STATUS: CREATE (new file, Phase 1).
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.business_profile import BusinessProfile


class BusinessRepository:
    """
    BusinessProfile ke saare DB operations.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        workspace_id: UUID,
        business_name: str,
        industry: str = "other",
        business_model: str = "d2c",
        city: str | None = None,
        country: str | None = None,
        currency: str = "USD",
        timezone: str = "UTC",
    ) -> BusinessProfile:
        """
        Naya business profile banata hai — per workspace sirf ek hi
        allowed hai (unique constraint workspace_id par lagayi hai model mein).
        """
        profile = BusinessProfile(
            workspace_id=workspace_id,
            business_name=business_name,
            industry=industry,
            business_model=business_model,
            city=city,
            country=country,
            currency=currency,
            timezone=timezone,
        )

        self.session.add(profile)
        await self.session.commit()
        await self.session.refresh(profile)

        return profile

    async def get_by_workspace_id(self, workspace_id: UUID) -> BusinessProfile | None:
        """
        Workspace ke liye business profile return karta hai.
        Unique constraint ki wajah se maximum ek hi result aayega.
        """
        result = await self.session.execute(
            select(BusinessProfile).where(
                BusinessProfile.workspace_id == workspace_id
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, profile_id: UUID) -> BusinessProfile | None:
        """
        Direct ID lookup — admin/internal use ke liye.
        """
        result = await self.session.execute(
            select(BusinessProfile).where(BusinessProfile.id == profile_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_and_workspace(
        self, profile_id: UUID, workspace_id: UUID
    ) -> BusinessProfile | None:
        """
        Ownership check ke saath fetch — workspace boundary enforce karta hai.
        """
        result = await self.session.execute(
            select(BusinessProfile).where(
                BusinessProfile.id == profile_id,
                BusinessProfile.workspace_id == workspace_id,
            )
        )
        return result.scalar_one_or_none()

    async def update(self, profile: BusinessProfile, **kwargs) -> BusinessProfile:
        """
        Generic update — jo fields kwargs mein aayen, bas wahi change hongi.
        """
        for key, value in kwargs.items():
            if hasattr(profile, key):
                setattr(profile, key, value)

        await self.session.commit()
        await self.session.refresh(profile)

        return profile

    async def delete(self, profile: BusinessProfile) -> None:
        """
        Business profile delete.
        """
        await self.session.delete(profile)
        await self.session.commit()
