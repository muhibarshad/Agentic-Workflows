from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.page import Page
    from app.models.chat import Chat
    from app.models.user import User


class IngestionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Website(Base):
    __tablename__ = "websites"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    base_url: Mapped[str] = mapped_column(
        String(2048),
        nullable=False,
    )

    total_pages: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    user: Mapped["User"] = relationship(
        back_populates="websites",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    pages: Mapped[list["Page"]] = relationship(
        "Page",
        back_populates="website",
        cascade="all, delete-orphan",
    )

    chats: Mapped[list["Chat"]] = relationship(
        back_populates="website",
        cascade="all, delete-orphan",
    )

    ingestion_status: Mapped[IngestionStatus] = mapped_column(
        SQLEnum(
            IngestionStatus,
            name="ingestionstatus",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        default=IngestionStatus.PENDING,
        server_default=IngestionStatus.PENDING.value,
        nullable=False,
    )
