"""
Tamper-evident audit trail (Phase 7/11).

hash_n = sha256(prev_hash || canonical(event fields))  per workspace.
Payloads are PII-redacted BEFORE hashing/storage — audit logs must never
become a secondary PII store.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEvent
from app.repositories.domain import AuditEventRepository
from app.utils.hashing import canonical_json, sha256_hex, to_jsonable
from app.utils.sanitizers import redact_obj

GENESIS_HASH = "0" * 64


def _event_digest(
    prev_hash: str,
    sequence: int,
    actor_type: str,
    actor_id: str | None,
    event_type: str,
    resource_type: str | None,
    resource_id: str | None,
    payload: dict,
) -> str:
    body = canonical_json(
        {
            "seq": sequence,
            "actor_type": actor_type,
            "actor_id": actor_id,
            "event_type": event_type,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "payload": payload,
        }
    )
    return sha256_hex(prev_hash + body)


class AuditService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.repo = AuditEventRepository(db, workspace_id)

    async def record(
        self,
        event_type: str,
        actor_type: str = "system",
        actor_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        payload: dict | None = None,
        commit: bool = True,
    ) -> AuditEvent:
        payload = to_jsonable(redact_obj(payload or {}))
        last = await self.repo.last()
        sequence = (last.sequence + 1) if last else 1
        prev_hash = last.hash if last else GENESIS_HASH
        actor_id = str(actor_id) if actor_id is not None else None
        resource_id = str(resource_id) if resource_id is not None else None
        digest = _event_digest(
            prev_hash,
            sequence,
            actor_type,
            actor_id,
            event_type,
            resource_type,
            resource_id,
            payload,
        )
        return await self.repo.create(
            commit=commit,
            sequence=sequence,
            actor_type=actor_type,
            actor_id=actor_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            payload=payload,
            prev_hash=prev_hash,
            hash=digest,
        )

    async def list(
        self, limit: int = 100, offset: int = 0, event_type: str | None = None
    ):
        return await self.repo.list(
            limit=limit,
            offset=offset,
            order_by=AuditEvent.sequence.desc(),
            event_type=event_type,
        )

    async def verify_chain(self) -> dict:
        prev = GENESIS_HASH
        events = await self.repo.ordered()
        for index, ev in enumerate(events, start=1):
            expected = _event_digest(
                prev,
                ev.sequence,
                ev.actor_type,
                ev.actor_id,
                ev.event_type,
                ev.resource_type,
                ev.resource_id,
                ev.payload,
            )
            if ev.sequence != index or ev.prev_hash != prev or ev.hash != expected:
                return {
                    "valid": False,
                    "events_checked": index,
                    "broken_at_sequence": ev.sequence,
                }
            prev = ev.hash
        return {
            "valid": True,
            "events_checked": len(events),
            "broken_at_sequence": None,
        }
