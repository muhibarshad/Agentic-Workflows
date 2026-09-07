"""
Workspace repository — DB operations for the tenant model.

Same pattern as UserRepository / WebsiteRepository:
- class-based, AsyncSession injected via __init__
- repository kabhi business logic nahi karta, sirf persistence
- exception raise karna service layer ki responsibility hai

STATUS: CREATE (new file, Phase 1).
"""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.workspace import Workspace


class WorkspaceRepository:
    """
    Workspace model ke saare DB operations yahan encapsulate hain.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, name: str, slug: str, plan: str = "free") -> Workspace:
        """
        Naya workspace banata hai. Slug unique hona chahiye —
        duplicate check service layer mein hoga.
        """
        workspace = Workspace(
            name=name,
            slug=slug,
            plan=plan,
        )

        self.session.add(workspace)
        await self.session.commit()
        await self.session.refresh(workspace)

        return workspace

    async def get_by_id(self, workspace_id: UUID) -> Workspace | None:
        """
        ID se workspace dhoondhta hai.
        """
        result = await self.session.execute(
            select(Workspace).where(Workspace.id == workspace_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_with_profile(self, workspace_id: UUID) -> Workspace | None:
        """
        Workspace + uska BusinessProfile ek hi query mein load karta hai
        (N+1 avoid karne ke liye selectinload use hota hai).
        """
        result = await self.session.execute(
            select(Workspace)
            .options(selectinload(Workspace.business_profile))
            .where(Workspace.id == workspace_id)
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Workspace | None:
        """
        Slug se workspace dhoondhta hai — URL-based lookups ke liye.
        """
        result = await self.session.execute(
            select(Workspace).where(Workspace.slug == slug)
        )
        return result.scalar_one_or_none()

    async def exists_by_slug(self, slug: str) -> bool:
        """
        Sirf existence check — duplicate slug detect karne ke liye.
        """
        result = await self.session.execute(
            select(Workspace.id).where(Workspace.slug == slug)
        )
        return result.scalar_one_or_none() is not None

    async def list_by_user(
        self, user_id: UUID, limit: int = 20, offset: int = 0
    ) -> list[Workspace]:
        """
        Ek user ke saare workspaces — User model mein workspace_id FK
        hone ki wajah se hum reverse lookup karte hain.
        """
        from app.models.user import User

        result = await self.session.execute(
            select(Workspace)
            .join(User, User.workspace_id == Workspace.id)
            .where(User.id == user_id)
            .order_by(Workspace.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_by_user(self, user_id: UUID) -> int:
        """
        Total count — pagination ke liye.
        """
        from app.models.user import User

        result = await self.session.execute(
            select(func.count())
            .select_from(Workspace)
            .join(User, User.workspace_id == Workspace.id)
            .where(User.id == user_id)
        )
        return result.scalar_one()

    async def update(self, workspace: Workspace, **kwargs) -> Workspace:
        """
        Generic update — jo bhi field kwargs mein aaye, wo set ho jayegi.
        """
        for key, value in kwargs.items():
            if hasattr(workspace, key):
                setattr(workspace, key, value)

        await self.session.commit()
        await self.session.refresh(workspace)

        return workspace

    async def delete(self, workspace: Workspace) -> None:
        """
        Workspace delete — cascade ki wajah se uski business_profile
        aur sab related data bhi automatically delete ho jayega.
        """
        await self.session.delete(workspace)
        await self.session.commit()
