"""
Per-run / per-agent / per-workspace cost tracking (Phase 10).

Prices are USD per 1M tokens. The heuristic engine is free, so offline runs
record tokens but cost 0 — the same code path prices LLM runs correctly.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.structured import Usage
from app.repositories.domain import UsageRepository

MODEL_PRICING_PER_MTOK: dict[str, tuple[float, float]] = {
    "heuristic": (0.0, 0.0),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gpt-4o-mini": (0.15, 0.60),
    "claude-haiku-5-5": (1.00, 5.00),
    "claude-sonnet-5-5": (3.00, 15.00),
}


def compute_cost(usage: Usage) -> float:
    key = usage.model if usage.engine != "heuristic" and usage.model else "heuristic"
    in_price, out_price = MODEL_PRICING_PER_MTOK.get(key, (0.0, 0.0))
    return round(
        (usage.input_tokens * in_price + usage.output_tokens * out_price) / 1_000_000, 8
    )


def estimate_cost(
    input_tokens: int, output_tokens: int, model: str = "heuristic"
) -> float:
    in_price, out_price = MODEL_PRICING_PER_MTOK.get(model, (0.0, 0.0))
    return round((input_tokens * in_price + output_tokens * out_price) / 1_000_000, 8)


class CostTracker:
    def __init__(self, db: AsyncSession, workspace_id: UUID):
        self.repo = UsageRepository(db, workspace_id)

    async def record(
        self, agent: str, usage: Usage | None, run_id: UUID | None = None
    ) -> float:
        if usage is None:
            return 0.0
        cost = compute_cost(usage)
        await self.repo.create(
            commit=False,
            workflow_run_id=run_id,
            agent_name=agent,
            engine=usage.engine,
            model=usage.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=cost,
            latency_ms=round(usage.latency_ms, 3),
        )
        return cost

    async def totals(self) -> dict:
        return await self.repo.totals()
