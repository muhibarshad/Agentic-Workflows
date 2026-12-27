"""
Knowledge sources — policies, FAQs, brand voice and uploaded documents that
agents ground their answers in (Phase 2), plus their embedded chunks.

Embeddings are stored as JSON float arrays produced by the LOCAL hashing
embedder (``app/rag/embedding/local_embedder.py``) — no external API is
needed. The existing pgvector ``chunks`` table stays dedicated to crawled
websites.
"""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    JSONType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkspaceScopedMixin,
)


class KnowledgeSourceType(str, enum.Enum):
    POLICY = "policy"
    FAQ = "faq"
    BRAND_VOICE = "brand_voice"
    PRODUCT_INFO = "product_info"
    DOCUMENT = "document"


class EmbeddingStatus(str, enum.Enum):
    PENDING = "pending"
    EMBEDDED = "embedded"
    FAILED = "failed"


class KnowledgeSource(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_sources"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default=KnowledgeSourceType.DOCUMENT.value
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    embedding_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=EmbeddingStatus.PENDING.value
    )
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Prompt-injection scan result at upload time (Phase 11).
    flagged_injection: Mapped[bool] = mapped_column(default=False, nullable=False)


class KnowledgeChunk(UUIDPrimaryKeyMixin, WorkspaceScopedMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_chunks"

    source_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
