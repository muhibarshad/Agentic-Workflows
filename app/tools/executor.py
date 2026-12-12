"""
Governed tool executor — the ONLY path from an agent decision to a side effect.

  permission -> argument validation -> idempotency lookup -> policy engine
  -> (approval request | approval validation) -> execute -> ledger + audit

Returns a ``ToolOutcome`` instead of raising for expected governance
outcomes (approval_required / denied), so workflows can pause cleanly.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, NotFoundError
from app.core.logging import get_logger
from app.observability.traces import span
from app.policies.engine import Decision
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import ToolCallRepository
from app.services.approval_service import ApprovalService
from app.services.policy_service import PolicyService
from app.tools.audit import record_tool_call
from app.tools.permissions import check_permission
from app.tools.registry import ToolContext, get_tool
from app.tools.validator import validate_arguments
from app.utils.hashing import canonical_json, sha256_hex, to_jsonable

logger = get_logger(__name__)


@dataclass
class ToolOutcome:
    tool: str
    status: str  # executed | deduplicated | approval_required | denied | failed
    result: dict | None = None
    approval_id: str | None = None
    policy: dict = field(default_factory=dict)
    error: str | None = None
    arguments: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in ("executed", "deduplicated")

    def to_dict(self) -> dict:
        return {
            "tool": self.tool,
            "status": self.status,
            "result": self.result,
            "approval_id": self.approval_id,
            "policy": self.policy,
            "error": self.error,
            "arguments": self.arguments,
        }


def make_idempotency_key(run_id, agent: str, tool: str, arguments: dict) -> str:
    return sha256_hex(f"{run_id}|{agent}|{tool}|{canonical_json(arguments)}")[:64]


class ToolExecutor:
    def __init__(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        workflow_run_id: UUID | None = None,
        trusted: bool = True,
        scopes: list[str] | None = None,
    ):
        self.db = db
        self.workspace_id = workspace_id
        self.workflow_run_id = workflow_run_id
        self.trusted = trusted
        self.scopes = scopes
        self.policy = PolicyService(db, workspace_id)
        self.approvals = ApprovalService(db, workspace_id)
        self.ledger = ToolCallRepository(db, workspace_id)

    async def call(
        self,
        agent: str,
        tool_name: str,
        arguments: dict | None = None,
        idempotency_key: str | None = None,
        approval_id: UUID | str | None = None,
        reason: str | None = None,
        require_approval: bool = False,
    ) -> ToolOutcome:
        spec = get_tool(tool_name)
        if spec is None:
            raise NotFoundError(f"Unknown tool '{tool_name}'")
        check_permission(agent, tool_name, self.scopes)
        model, args = validate_arguments(spec, arguments)
        key = idempotency_key or make_idempotency_key(
            self.workflow_run_id, agent, tool_name, args
        )

        previous = await self.ledger.get_by(idempotency_key=key)
        if previous is not None and previous.status == "executed":
            return ToolOutcome(
                tool_name, "deduplicated", previous.result, arguments=args
            )

        evaluation = await self.policy.evaluate(
            tool_name,
            args,
            agent=agent,
            trusted_agent=self.trusted,
            workflow_run_id=self.workflow_run_id,
        )
        if evaluation.decision == Decision.DENY:
            await self.db.commit()
            logger.warning(f"Tool {tool_name} denied for {agent}: {evaluation.reasons}")
            return ToolOutcome(
                tool_name,
                "denied",
                policy=evaluation.to_dict(),
                error="; ".join(evaluation.reasons),
                arguments=args,
            )

        approval = None
        if (
            evaluation.decision == Decision.REQUIRE_APPROVAL
            or require_approval
            or approval_id
        ):
            if approval_id is None:
                await self.db.commit()
                request = await self.approvals.request(
                    tool_name,
                    args,
                    evaluation.risk_level.value,
                    requested_by=agent,
                    reason=reason
                    or "; ".join(evaluation.reasons)
                    or "Human review requested",
                    workflow_run_id=self.workflow_run_id,
                )
                return ToolOutcome(
                    tool_name,
                    "approval_required",
                    approval_id=str(request.id),
                    policy=evaluation.to_dict(),
                    arguments=args,
                )
            from app.services.approval_service import ApprovalInvalidError

            try:
                approval = await self.approvals.validate_for_execution(
                    UUID(str(approval_id)), tool_name, args
                )
            except ApprovalInvalidError as exc:
                logger.warning(f"Tool {tool_name} blocked for {agent}: {exc}")
                return ToolOutcome(
                    tool_name,
                    "denied",
                    approval_id=str(approval_id),
                    policy=evaluation.to_dict(),
                    error=str(exc),
                    arguments=args,
                )

        profile = await BusinessRepository(self.db).get_by_workspace_id(
            self.workspace_id
        )
        ctx = ToolContext(
            self.db,
            self.workspace_id,
            agent,
            self.workflow_run_id,
            (profile.integrations if profile else {}) or {},
            key,
        )
        start = time.perf_counter()
        try:
            async with span(
                f"tool.{tool_name}",
                kind="tool",
                agent=agent,
                workspace_id=str(self.workspace_id),
            ):
                result = to_jsonable(await spec.handler(ctx, model))
        except AppException as exc:
            await self.db.rollback()
            await record_tool_call(
                self.db,
                self.workspace_id,
                agent=agent,
                tool_name=tool_name,
                category=spec.category.value,
                arguments=args,
                status="failed",
                idempotency_key=f"{key[:40]}:failed:{uuid4().hex[:12]}",
                error=exc.message,
                workflow_run_id=self.workflow_run_id,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
            await self.db.commit()
            return ToolOutcome(
                tool_name,
                "failed",
                error=exc.message,
                policy=evaluation.to_dict(),
                arguments=args,
            )

        await record_tool_call(
            self.db,
            self.workspace_id,
            agent=agent,
            tool_name=tool_name,
            category=spec.category.value,
            arguments=args,
            status="executed",
            idempotency_key=key,
            result=result,
            approval_id=approval.id if approval else None,
            workflow_run_id=self.workflow_run_id,
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        if approval is not None:
            await self.approvals.consume(approval)
        await self.db.commit()
        return ToolOutcome(
            tool_name,
            "executed",
            result,
            policy=evaluation.to_dict(),
            approval_id=str(approval.id) if approval else None,
            arguments=args,
        )
