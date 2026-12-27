"""
Approval lifecycle (Phase 7): request -> decide -> validate -> consume.

Critical rules implemented here:
  * Approval is bound to the SHA-256 of the exact arguments shown to the
    human. Executing with different arguments INVALIDATES the approval.
  * Approvals carry an HMAC signature over (id | args hash | expiry); a
    forged/tampered row fails verification.
  * Approvals expire (TTL) and are single-use (CONSUMED after execution).
  * Members may approve LOW/MEDIUM only; HIGH/CRITICAL need owner/admin.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from app.core.logging import get_logger
from app.models import ApprovalRequest, ApprovalStatus, User
from app.models._base import ensure_aware, utcnow
from app.policies.risk_classifier import RiskLevel
from app.repositories.domain import ApprovalRepository
from app.services.audit_service import AuditService
from app.utils.hashing import hash_arguments, hmac_sign, hmac_verify, to_jsonable

logger = get_logger(__name__)


class ApprovalInvalidError(ValidationError):
    pass


def _signing_key() -> str:
    return settings.approval_signing_key or settings.secret_key


def _signature_message(approval: ApprovalRequest) -> str:
    expires = ensure_aware(approval.expires_at)
    return f"{approval.id}|{approval.arguments_hash}|{expires.isoformat() if expires else ''}"


class ApprovalService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.repo = ApprovalRepository(db, workspace_id)
        self.audit = AuditService(db, workspace_id)

    async def request(
        self,
        action: str,
        arguments: dict,
        risk_level: str,
        requested_by: str,
        reason: str | None = None,
        workflow_run_id: UUID | None = None,
        ttl_hours: int | None = None,
    ) -> ApprovalRequest:
        arguments = to_jsonable(arguments)
        expires = utcnow() + timedelta(hours=ttl_hours or settings.approval_ttl_hours)
        approval = await self.repo.create(
            commit=False,
            workflow_run_id=workflow_run_id,
            action=action,
            arguments=arguments,
            arguments_hash=hash_arguments(arguments),
            risk_level=RiskLevel(risk_level).value,
            reason=reason,
            requested_by=requested_by,
            status=ApprovalStatus.PENDING.value,
            expires_at=expires,
        )
        await self.audit.record(
            "approval.requested",
            actor_type="agent",
            actor_id=requested_by,
            resource_type="approval",
            resource_id=str(approval.id),
            payload={"action": action, "risk_level": risk_level, "reason": reason},
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(approval)
        logger.info(
            f"Approval requested: {approval.id} action={action} risk={risk_level}"
        )
        return approval

    async def get(self, approval_id: UUID) -> ApprovalRequest:
        approval = await self.repo.get(approval_id)
        if approval is None:
            raise NotFoundError("Approval request not found")
        return approval

    async def list(self, status: str | None = None, limit: int = 50, offset: int = 0):
        await self.expire_stale()
        return await self.repo.list(limit=limit, offset=offset, status=status)

    async def _mark_expired_if_needed(self, approval: ApprovalRequest) -> bool:
        if approval.status in (
            ApprovalStatus.PENDING.value,
            ApprovalStatus.APPROVED.value,
        ) and (ensure_aware(approval.expires_at) < utcnow()):
            approval.status = ApprovalStatus.EXPIRED.value
            await self.audit.record(
                "approval.expired",
                resource_type="approval",
                resource_id=str(approval.id),
                commit=False,
            )
            await self.db.commit()
            return True
        return False

    async def decide(
        self, approval_id: UUID, user: User, approve: bool, note: str | None = None
    ) -> ApprovalRequest:
        approval = await self.get(approval_id)
        if await self._mark_expired_if_needed(approval):
            raise ConflictError("Approval request has expired")
        if approval.status not in (
            ApprovalStatus.PENDING.value,
            ApprovalStatus.ESCALATED.value,
        ):
            raise ConflictError(f"Approval is already {approval.status}")
        if RiskLevel(approval.risk_level) >= RiskLevel.HIGH and user.role not in (
            "owner",
            "admin",
        ):
            raise PermissionDeniedError(
                "High/critical risk approvals require owner or admin"
            )
        if approval.status == ApprovalStatus.ESCALATED.value and user.role != "owner":
            raise PermissionDeniedError(
                "Escalated approvals can only be decided by the owner"
            )

        approval.status = (
            ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
        ).value
        approval.decided_by = user.id
        approval.decided_at = utcnow()
        approval.decision_note = note
        if approve:
            approval.signature = hmac_sign(_signing_key(), _signature_message(approval))
        await self.audit.record(
            "approval.approved" if approve else "approval.rejected",
            actor_type="user",
            actor_id=str(user.id),
            resource_type="approval",
            resource_id=str(approval.id),
            payload={
                "action": approval.action,
                "note": note,
                "arguments_hash": approval.arguments_hash,
            },
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(approval)
        return approval

    async def escalate(
        self, approval_id: UUID, user: User, note: str | None = None
    ) -> ApprovalRequest:
        approval = await self.get(approval_id)
        if approval.status != ApprovalStatus.PENDING.value:
            raise ConflictError(f"Approval is already {approval.status}")
        approval.status = ApprovalStatus.ESCALATED.value
        approval.decision_note = note
        await self.audit.record(
            "approval.escalated",
            actor_type="user",
            actor_id=str(user.id),
            resource_type="approval",
            resource_id=str(approval.id),
            payload={"note": note},
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(approval)
        return approval

    async def validate_for_execution(
        self, approval_id: UUID, action: str, arguments: dict
    ) -> ApprovalRequest:
        """Raise ApprovalInvalidError unless this approval authorizes EXACTLY
        this action with EXACTLY these arguments, right now."""
        approval = await self.get(approval_id)
        if await self._mark_expired_if_needed(approval):
            raise ApprovalInvalidError("Approval has expired")
        if approval.status != ApprovalStatus.APPROVED.value:
            raise ApprovalInvalidError(f"Approval is {approval.status}, not approved")
        if approval.action != action:
            raise ApprovalInvalidError("Approval was granted for a different action")
        if not hmac_verify(
            _signing_key(), _signature_message(approval), approval.signature
        ):
            raise ApprovalInvalidError("Approval signature is invalid")
        if hash_arguments(to_jsonable(arguments)) != approval.arguments_hash:
            approval.status = ApprovalStatus.INVALIDATED.value
            await self.audit.record(
                "approval.invalidated",
                resource_type="approval",
                resource_id=str(approval.id),
                payload={"reason": "arguments changed after approval"},
                commit=False,
            )
            await self.db.commit()
            raise ApprovalInvalidError(
                "Arguments changed after approval — approval invalidated, re-approval required"
            )
        return approval

    async def consume(self, approval: ApprovalRequest) -> None:
        approval.status = ApprovalStatus.CONSUMED.value
        approval.consumed_at = utcnow()
        await self.audit.record(
            "approval.consumed",
            resource_type="approval",
            resource_id=str(approval.id),
            commit=False,
        )
        await self.db.commit()

    async def expire_stale(self) -> int:
        stale = await self.repo.pending_expired(utcnow())
        for approval in stale:
            approval.status = ApprovalStatus.EXPIRED.value
        if stale:
            await self.db.commit()
        return len(stale)
