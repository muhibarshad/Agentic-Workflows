from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.website import Website


class Chat(Base):
    __tablename__ = "chats"

    # 🆔 Primary Key
    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    # 👤 User who asked question
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 🌐 Website context (RAG source)
    website_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("websites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ❓ User question
    question: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # 🤖 AI answer
    answer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # 🧠 Retrieved chunks (debugging / RAG transparency)
    retrieved_context: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # ⏱ created time
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # 🔗 relationships

    user: Mapped["User"] = relationship(
        "User",
        back_populates="chats",
    )

    website: Mapped["Website"] = relationship(
        "Website",
        back_populates="chats",
    )
