"""
Onboarding orchestration (Phase 2): step-by-step save of the 6-step wizard,
status/gap detection and blueprint generation via the OnboardingAgent.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.onboarding_agent import STEP_NAMES, OnboardingAgent
from app.core.exceptions import NotFoundError
from app.memory.context_assembler import ContextAssembler
from app.memory.memory_manager import MemoryManager
from app.memory.provenance import SourceType
from app.models import BusinessProfile
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import KnowledgeSourceRepository
from app.schemas.onboarding import (
    CustomersStep,
    GoalsStep,
    IdentityStep,
    IntegrationsStep,
    OnboardingStatus,
    PoliciesStep,
    ProductsStep,
)
from app.services.audit_service import AuditService
from app.services.customer_service import CustomerService
from app.services.product_service import ProductService
from app.utils.hashing import to_jsonable


class OnboardingService:
    def __init__(
        self, db: AsyncSession, workspace_id: UUID, actor_id: str | None = None
    ):
        self.db = db
        self.workspace_id = workspace_id
        self.actor_id = actor_id
        self.business_repo = BusinessRepository(db)
        self.agent = OnboardingAgent()

    async def _profile(self) -> BusinessProfile:
        profile = await self.business_repo.get_by_workspace_id(self.workspace_id)
        if profile is None:
            raise NotFoundError("No business profile found for this workspace")
        return profile

    def _advance(self, profile: BusinessProfile, step_number: int) -> None:
        profile.onboarding_step = max(profile.onboarding_step or 0, step_number)

    async def save_step(self, step: str, data) -> OnboardingStatus:
        profile = await self._profile()
        if step == "identity":
            assert isinstance(data, IdentityStep)
            payload = data.model_dump(mode="json")
            payload["currency"] = payload["currency"].upper()
            for k, v in payload.items():
                setattr(profile, k, v)
            self._advance(profile, 1)
        elif step == "products":
            assert isinstance(data, ProductsStep)
            service = ProductService(self.db, self.workspace_id)
            for product in data.products:
                await service.create(product, commit=False)
            self._advance(profile, 2)
        elif step == "customers":
            assert isinstance(data, CustomersStep)
            service = CustomerService(self.db, self.workspace_id)
            for seg in data.segments:
                await service.create_segment(seg, commit=False)
            profile.target_market = {
                **(profile.target_market or {}),
                "summary": data.target_market,
                "geography": data.geography,
                "languages": data.languages,
            }
            self._advance(profile, 3)
        elif step == "policies":
            assert isinstance(data, PoliciesStep)
            policies = data.model_dump(exclude_none=True)
            profile.policies = to_jsonable(policies)
            # Stable, owner-provided policies become long-term business memory.
            memory = MemoryManager(self.db, self.workspace_id)
            for key in ("refund_policy", "shipping_policy", "communication_tone"):
                if policies.get(key):
                    await memory.write(
                        "business_profile",
                        f"policy:{key}",
                        str(policies[key]),
                        SourceType.USER_INPUT,
                        created_by=f"user:{self.actor_id}",
                        business_approved=True,
                        commit=False,
                    )
            self._advance(profile, 4)
        elif step == "integrations":
            assert isinstance(data, IntegrationsStep)
            profile.integrations = data.model_dump()
            self._advance(profile, 5)
        elif step == "goals":
            assert isinstance(data, GoalsStep)
            profile.goals = to_jsonable(data.model_dump(exclude_none=True))
            self._advance(profile, 6)
        else:
            raise NotFoundError(f"Unknown onboarding step '{step}'")

        await AuditService(self.db, self.workspace_id).record(
            f"onboarding.step.{step}",
            actor_type="user",
            actor_id=self.actor_id,
            resource_type="business_profile",
            resource_id=str(profile.id),
            commit=False,
        )
        await self.db.commit()
        return await self.status()

    async def status(self) -> OnboardingStatus:
        profile = await self._profile()
        context, _ = await ContextAssembler(self.db, self.workspace_id).assemble(
            include_memory=False, token_budget=1_000_000
        )
        context = await self._with_knowledge_kinds(context)
        steps = self.agent.step_status(context)
        return OnboardingStatus(
            current_step=profile.onboarding_step or 0,
            completed=all(steps.values()),
            steps=steps,
            missing_information=self.agent.missing_information(context),
        )

    async def _with_knowledge_kinds(self, context):
        sources = await KnowledgeSourceRepository(self.db, self.workspace_id).list(
            limit=500
        )
        from dataclasses import replace

        return replace(
            context,
            knowledge=[
                {"source_type": s.source_type, "title": s.title} for s in sources
            ],
        )

    async def generate_blueprint(self) -> dict:
        profile = await self._profile()
        context, _ = await ContextAssembler(self.db, self.workspace_id).assemble(
            include_memory=False, token_budget=1_000_000
        )
        context = await self._with_knowledge_kinds(context)
        result = await self.agent.run({}, context)
        blueprint = result.output["blueprint"]
        profile.blueprint = to_jsonable(blueprint)
        profile.onboarding_completed = all(result.output["steps"].values())
        await AuditService(self.db, self.workspace_id).record(
            "onboarding.blueprint_generated",
            actor_type="agent",
            actor_id="onboarding",
            resource_type="business_profile",
            resource_id=str(profile.id),
            payload={"readiness_score": blueprint["readiness_score"]},
            commit=False,
        )
        await self.db.commit()
        return blueprint

    async def get_blueprint(self) -> dict:
        profile = await self._profile()
        if not profile.blueprint:
            return await self.generate_blueprint()
        return profile.blueprint


__all__ = ["OnboardingService", "STEP_NAMES"]
