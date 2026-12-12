"""
Memory manager / service: create -> validate (policy) -> store -> retrieve
-> expire. Retrieval ranks by relevance x importance x recency.
"""

from __future__ import annotations

import math
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from app.memory.crypto import decrypt, encrypt
from app.memory.memory_policies import (
    CATEGORY_IMPORTANCE,
    MemoryWriteRequest,
    WriteAction,
    WriteDecision,
    decide,
)
from app.memory.provenance import Provenance, SourceType
from app.models import MemoryEntry
from app.models._base import ensure_aware, utcnow
from app.models.memory import MemoryStatus
from app.rag.embedding.local_embedder import tokenize
from app.repositories.domain import MemoryRepository


class MemoryManager:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.repo = MemoryRepository(db, workspace_id)

    async def write(
        self,
        category: str,
        key: str,
        content: str,
        source_type: SourceType | str,
        created_by: str,
        scope_key: str | None = None,
        source_id: str | None = None,
        workflow_run_id: UUID | None = None,
        business_approved: bool = False,
        allow_sensitive: bool = False,
        confidence: float = 1.0,
        importance: float | None = None,
        evidence: list[str] | None = None,
        commit: bool = True,
    ) -> tuple[MemoryEntry | None, WriteDecision]:
        source_type = SourceType(source_type)
        decision = decide(
            MemoryWriteRequest(
                category=category,
                key=key,
                content=content,
                source_type=source_type.value,
                created_by=created_by,
                business_approved=business_approved,
                allow_sensitive=allow_sensitive,
                confidence=confidence,
            )
        )
        if not decision.persists:
            return None, decision

        status = (
            MemoryStatus.PENDING_REVIEW
            if decision.action == WriteAction.STORE_PENDING_REVIEW
            else MemoryStatus.ACTIVE
        ).value
        encrypted = decision.action == WriteAction.STORE_ENCRYPTED
        prov = Provenance(
            source_type,
            created_by,
            source_id,
            str(workflow_run_id) if workflow_run_id else None,
            evidence or [],
        )
        entry = await self.repo.create(
            commit=commit,
            category=category,
            scope_key=scope_key,
            key=key,
            content=encrypt(content) if encrypted else content,
            importance=(
                importance
                if importance is not None
                else CATEGORY_IMPORTANCE.get(category, 0.5)
            ),
            confidence=confidence,
            is_sensitive=decision.is_sensitive,
            is_encrypted=encrypted,
            is_immutable=category == "approval_history",
            status=status,
            source_type=source_type.value,
            source_id=source_id,
            created_by=created_by,
            workflow_run_id=workflow_run_id,
            provenance=prov.to_dict(),
            expires_at=(utcnow() + decision.ttl) if decision.ttl else None,
        )
        return entry, decision

    def read_content(self, entry: MemoryEntry) -> str:
        return decrypt(entry.content) if entry.is_encrypted else entry.content

    async def get(self, memory_id: UUID) -> MemoryEntry:
        entry = await self.repo.get(memory_id)
        if entry is None:
            raise NotFoundError("Memory entry not found")
        return entry

    async def review(self, memory_id: UUID, approve: bool) -> MemoryEntry:
        entry = await self.get(memory_id)
        if entry.status != MemoryStatus.PENDING_REVIEW.value:
            raise ValidationError("Memory entry is not pending review")
        entry.status = (MemoryStatus.ACTIVE if approve else MemoryStatus.REJECTED).value
        await self.db.commit()
        return entry

    async def delete(self, memory_id: UUID) -> None:
        entry = await self.get(memory_id)
        if entry.is_immutable:
            raise PermissionDeniedError("Approval history memory is immutable")
        await self.repo.delete(entry)

    async def expire(self) -> int:
        now = utcnow()
        count = 0
        for entry in await self.repo.active(limit=100_000):
            expires = ensure_aware(entry.expires_at)
            if expires is not None and expires <= now:
                entry.status = MemoryStatus.EXPIRED.value
                count += 1
        if count:
            await self.db.commit()
        return count

    async def recall(
        self,
        query: str = "",
        category: str | None = None,
        scope_key: str | None = None,
        limit: int = 10,
        include_sensitive: bool = False,
    ) -> list[dict]:
        """Rank active, non-expired memories by relevance*importance*recency."""
        await self.expire()
        now = utcnow()
        qtokens = set(tokenize(query))
        ranked = []
        for entry in await self.repo.active(
            category=category, scope_key=scope_key, limit=1000
        ):
            if entry.is_sensitive and not include_sensitive:
                continue
            content = self.read_content(entry)
            age_days = max(
                (now - ensure_aware(entry.created_at)).total_seconds() / 86400, 0
            )
            recency = math.exp(-age_days / 30)
            relevance = (
                len(qtokens & set(tokenize(content + " " + entry.key))) / len(qtokens)
                if qtokens
                else 0.5
            )
            score = 0.5 * relevance + 0.3 * entry.importance + 0.2 * recency
            ranked.append((score, entry, content))
        ranked.sort(key=lambda r: r[0], reverse=True)
        out = []
        for score, entry, content in ranked[:limit]:
            entry.last_accessed_at = now
            out.append(
                {
                    "id": str(entry.id),
                    "category": entry.category,
                    "key": entry.key,
                    "content": content,
                    "score": round(score, 4),
                    "source_type": entry.source_type,
                    "created_by": entry.created_by,
                }
            )
        if out:
            await self.db.commit()
        return out
