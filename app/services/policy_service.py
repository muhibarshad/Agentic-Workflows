"""
Policy enforcement service — runs the pure ``PolicyEngine`` with the
workspace's business policies and persists every decision (Phase 7).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.policies.engine import PolicyEvaluation, policy_engine
from app.policies.rules import effective_policies
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import PolicyDecisionRepository
from app.utils.hashing import to_jsonable
from app.utils.sanitizers import redact_obj


class PolicyService:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id
        self.decisions = PolicyDecisionRepository(db, workspace_id)
        self._policies: dict | None = None

    async def policies(self) -> dict:
        if self._policies is None:
            profile = await BusinessRepository(self.db).get_by_workspace_id(
                self.workspace_id
            )
            self._policies = effective_policies(profile.policies if profile else None)
        return self._policies

    async def evaluate(
        self,
        action: str,
        arguments: dict,
        agent: str | None = None,
        trusted_agent: bool = True,
        workflow_run_id: UUID | None = None,
        persist: bool = True,
    ) -> PolicyEvaluation:
        evaluation = policy_engine.evaluate(
            action,
            arguments,
            await self.policies(),
            agent=agent,
            trusted_agent=trusted_agent,
        )
        if persist:
            await self.decisions.create(
                commit=False,
                workflow_run_id=workflow_run_id,
                agent_name=agent,
                action=action,
                arguments=to_jsonable(redact_obj(arguments)),
                decision=evaluation.decision.value,
                risk_level=evaluation.risk_level.value,
                reasons=evaluation.reasons,
                violated_rules=evaluation.violated_rules,
            )
        return evaluation
