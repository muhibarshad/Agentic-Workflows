"""
Context assembler (Phase 3/8) — builds the AgentContext snapshot for a run,
respecting a token budget.

Priority order when the budget is tight (highest kept first):
  1. business profile + policies   (never dropped)
  2. products (by stock/margin)
  3. customer segments
  4. relevant memories
  5. knowledge snippets
"""

from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentContext
from app.config import settings
from app.memory.memory_manager import MemoryManager
from app.policies.rules import effective_policies
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import (
    CustomerSegmentRepository,
    ExternalAgentRepository,
    ProductRepository,
)
from app.services.knowledge_service import KnowledgeService
from app.utils.tokens import count_tokens


def _tokens(value) -> int:
    return count_tokens(json.dumps(value, default=str))


def product_to_dict(p) -> dict:
    return {
        "id": str(p.id),
        "name": p.name,
        "sku": p.sku,
        "category": p.category,
        "description": (p.description or "")[:300],
        "price": float(p.price),
        "cost": float(p.cost or 0),
        "currency": p.currency,
        "stock_quantity": p.stock_quantity,
        "reorder_level": p.reorder_level,
        "margin_percent": p.margin_percent,
        "is_active": p.is_active,
    }


def segment_to_dict(s) -> dict:
    return {
        "id": str(s.id),
        "name": s.name,
        "geography": s.geography,
        "language": s.language,
        "persona": (s.persona or "")[:300],
        "pain_points": s.pain_points,
        "preferred_channels": s.preferred_channels,
        "size_estimate": s.size_estimate,
    }


def profile_to_dict(profile) -> dict:
    if profile is None:
        return {}
    return {
        "business_name": profile.business_name,
        "industry": profile.industry,
        "business_model": profile.business_model,
        "city": profile.city,
        "country": profile.country,
        "currency": profile.currency,
        "timezone": profile.timezone,
        "website": profile.website,
        "description": profile.description,
        "target_market": profile.target_market,
        "policies": profile.policies,
        "integrations": profile.integrations,
        "goals": profile.goals,
    }


class ContextAssembler:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    async def assemble(
        self,
        query: str = "",
        token_budget: int | None = None,
        include_knowledge: bool = True,
        include_memory: bool = True,
        extra: dict | None = None,
    ) -> tuple[AgentContext, dict]:
        budget = token_budget or settings.context_token_budget
        profile = await BusinessRepository(self.db).get_by_workspace_id(
            self.workspace_id
        )
        business = profile_to_dict(profile)
        policies = effective_policies(business.get("policies"))

        products = [
            product_to_dict(p)
            for p in await ProductRepository(self.db, self.workspace_id).search(
                active_only=True, limit=200
            )
        ]
        products.sort(
            key=lambda p: (p["stock_quantity"] > 0, p["margin_percent"]), reverse=True
        )
        segments = [
            segment_to_dict(s)
            for s in await CustomerSegmentRepository(self.db, self.workspace_id).list(
                limit=50
            )
        ]
        memories = (
            await MemoryManager(self.db, self.workspace_id).recall(query, limit=10)
            if include_memory
            else []
        )
        knowledge = []
        if include_knowledge and query:
            hits = await KnowledgeService(self.db, self.workspace_id).search(
                query, top_k=5
            )
            knowledge = [h.model_dump(mode="json") for h in hits]
        externals = [
            {
                "id": str(a.id),
                "name": a.name,
                "base_url": a.base_url,
                "skills": a.skills,
                "trusted": a.trusted,
                "api_key_encrypted": a.api_key_encrypted,
            }
            for a in await ExternalAgentRepository(self.db, self.workspace_id).list(
                limit=20, enabled=True
            )
        ]

        used = _tokens(business) + _tokens(policies)
        report = {"budget": budget, "dropped": {}}
        kept: dict[str, list] = {}
        for name, items in (
            ("products", products),
            ("segments", segments),
            ("memories", memories),
            ("knowledge", knowledge),
        ):
            kept[name] = []
            for item in items:
                cost = _tokens(item)
                if used + cost > budget:
                    report["dropped"][name] = report["dropped"].get(name, 0) + 1
                    continue
                kept[name].append(item)
                used += cost
        report["used_tokens"] = used

        context = AgentContext(
            workspace_id=str(self.workspace_id),
            business=business,
            policies=policies,
            products=kept["products"],
            segments=kept["segments"],
            knowledge=kept["knowledge"],
            memories=kept["memories"],
            external_agents=externals,
            extra=extra or {},
        )
        return context, report
