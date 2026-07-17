from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# =====================================================
# Database Engine
# =====================================================

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
)


# =====================================================
# Session Factory
# =====================================================

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# =====================================================
# Base Model
# =====================================================


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy ORM models.
    """

    pass


# =====================================================
# Dependency
# =====================================================


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Creates a database session for each request and
    automatically closes it after the request finishes.
    """

    async with AsyncSessionLocal() as session:
        yield session
