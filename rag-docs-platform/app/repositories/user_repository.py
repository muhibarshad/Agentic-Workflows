from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """
    User model ke saare DB operations yahan encapsulate hain.
    Service layer sirf isay call karega, kabhi session.execute()
    direct nahi likhega.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, full_name: str, email: str, password_hash: str) -> User:
        """
        Naya user object banata hai aur DB mein commit karta hai.
        """
        user = User(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
        )

        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)  # DB-generated fields (id, created_at) load karne ke liye

        return user

    async def get_by_id(self, user_id: UUID) -> User | None:
        """
        ID se ek user dhoondhta hai. Nahi milta to None return
        karta hai — exception raise karna service layer ki
        responsibility hai, repository ki nahi.
        """
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        """
        Login aur duplicate-signup check dono ke liye use hoga.
        """
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def exists_by_email(self, email: str) -> bool:
        """
        Sirf existence check karna ho (poora object nahi chahiye)
        to yeh lighter query use hogi — signup ke duplicate check mein.
        """
        result = await self.session.execute(
            select(User.id).where(User.email == email)
        )
        return result.scalar_one_or_none() is not None

    async def update(self, user: User, **kwargs) -> User:
        """
        Generic update — jo bhi field kwargs mein aaye, wo set ho jayegi.
        Example: await repo.update(user, full_name="New Name")
        """
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)

        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def delete(self, user: User) -> None:
        """
        User delete — cascade ki wajah se uski websites, pages,
        chats bhi automatically delete ho jayengi (model mein
        ondelete='CASCADE' set hai).
        """
        await self.session.delete(user)
        await self.session.commit()