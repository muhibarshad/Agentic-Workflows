"""
Supervisor agent (Phase 5): delegation, parallel execution, failure
isolation, conflict detection/resolution and aggregation.

    parallel:   inventory  ||  marketing     (asyncio.gather + per-agent timeout)
    sequential: sales  (only if stock is sufficient)
    then:       detect_conflicts -> resolve_conflicts -> aggregate
"""

from __future__ import annotations

import asyncio
import time

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.agents.inventory_agent import InventoryAgent
from app.agents.marketing_agent import MarketingAgent
from app.agents.sales_agent import SalesAgent
from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class SupervisorAgent(BaseAgent):
    name = "supervisor"
    description = "Delegates to specialists, runs them in parallel, resolves conflicts, aggregates."
    department = "core"
    allowed_tools = frozenset({"get_business_profile"})

    def __init__(
        self,
        agents: dict[str, BaseAgent] | None = None,
        timeout: float | None = None,
        **kw,
    ):
        super().__init__(**kw)
        self.agents = agents or {
            "inventory": InventoryAgent(),
            "marketing": MarketingAgent(),
            "sales": SalesAgent(),
        }
        self.timeout = timeout or settings.agent_timeout_seconds

    async def _safe_run(
        self, name: str, task: dict, context: AgentContext
    ) -> AgentResult:
        agent = self.agents.get(name)
        if agent is None:
            return AgentResult(agent=name, success=False, error="agent_not_registered")
        try:
            return await asyncio.wait_for(
                agent.run(task, context), timeout=self.timeout
            )
        except asyncio.TimeoutError:
            logger.warning(f"Agent {name} timed out after {self.timeout}s")
            return self.handle_failure(name, "timeout")
        except Exception as exc:  # failure isolation: one agent never crashes the run
            logger.exception(f"Agent {name} failed")
            return self.handle_failure(name, f"{type(exc).__name__}: {exc}")

    def handle_failure(self, name: str, error: str) -> AgentResult:
        return AgentResult(
            agent=name,
            success=False,
            error=error,
            confidence=0.0,
            notes=[f"{name} failed — continuing with degraded results"],
        )

    def detect_conflicts(
        self, results: dict[str, AgentResult], context: AgentContext
    ) -> list[dict]:
        conflicts = []
        marketing = results.get("marketing")
        inventory = results.get("inventory")
        if marketing and marketing.success:
            campaign = marketing.output.get("campaign", {})
            disc = float(campaign.get("discount_percent") or 0)
            limit = float(context.policies.get("max_discount_percent", 20))
            hard = float(context.policies.get("hard_max_discount_percent", 60))
            if disc > hard:
                conflicts.append(
                    {"type": "discount_above_hard_cap", "value": disc, "limit": hard}
                )
            elif disc > limit:
                conflicts.append(
                    {"type": "discount_above_policy", "value": disc, "limit": limit}
                )
            if inventory and inventory.success:
                sellable = set(inventory.output.get("sellable_product_ids", []))
                promoted = set(campaign.get("product_ids", []))
                oos = promoted - sellable
                if oos:
                    conflicts.append(
                        {"type": "promoting_out_of_stock", "product_ids": sorted(oos)}
                    )
                min_margin = inventory.output.get("min_margin_percent", 100)
                if disc and min_margin - disc < 5:
                    conflicts.append(
                        {
                            "type": "margin_erosion",
                            "discount": disc,
                            "min_margin": min_margin,
                        }
                    )
        return conflicts

    def resolve_conflicts(
        self,
        conflicts: list[dict],
        results: dict[str, AgentResult],
        context: AgentContext,
    ) -> list[dict]:
        resolutions = []
        marketing = results.get("marketing")
        if not marketing:
            return resolutions
        campaign = marketing.output.get("campaign", {})
        for c in conflicts:
            if c["type"] == "discount_above_hard_cap":
                campaign["discount_percent"] = c["limit"]
                resolutions.append(
                    {**c, "resolution": f"Clamped discount to hard cap {c['limit']}%"}
                )
            elif c["type"] == "discount_above_policy":
                resolutions.append(
                    {
                        **c,
                        "resolution": "Kept requested discount; approval will be required",
                    }
                )
            elif c["type"] == "promoting_out_of_stock":
                campaign["product_ids"] = [
                    p
                    for p in campaign.get("product_ids", [])
                    if p not in c["product_ids"]
                ]
                resolutions.append(
                    {
                        **c,
                        "resolution": "Removed out-of-stock products from the campaign",
                    }
                )
            elif c["type"] == "margin_erosion":
                safe = max(0.0, float(c["min_margin"]) - 5)
                safe = float(int(safe // 5 * 5))
                if safe < float(campaign.get("discount_percent") or 0):
                    campaign["discount_percent"] = safe
                    resolutions.append(
                        {
                            **c,
                            "resolution": f"Reduced discount to {safe:g}% to protect margin",
                        }
                    )
        # keep the proposed action in sync with the resolved campaign
        for action in marketing.actions:
            if action.tool == "create_campaign_draft":
                action.arguments = dict(campaign)
        marketing.output["discount_percent"] = campaign.get("discount_percent")
        return resolutions

    async def run(self, task, context):
        started = time.perf_counter()
        plan = task.get("plan", {})
        agents_needed = set(
            plan.get("required_agents") or ["inventory", "marketing", "sales"]
        )
        slots = plan.get("slots", task.get("slots", {}))
        sub_task = {**slots, "budget": slots.get("budget", 0)}

        parallel = [n for n in ("inventory", "marketing") if n in agents_needed]
        outputs = await asyncio.gather(
            *(self._safe_run(n, sub_task, context) for n in parallel)
        )
        results: dict[str, AgentResult] = dict(zip(parallel, outputs))

        inv = results.get("inventory")
        stock_ok = (
            inv.output.get("stock_sufficient", False) if inv and inv.success else False
        )
        if "sales" in agents_needed:
            if inv is None or stock_ok or inv.output.get("sellable_product_ids"):
                mk = results.get("marketing")
                results["sales"] = await self._safe_run(
                    "sales",
                    {
                        "mode": "sell",
                        "marketing": mk.output if mk and mk.success else {},
                    },
                    context,
                )
            else:
                results["sales"] = AgentResult(
                    agent="sales",
                    success=False,
                    error="skipped_no_stock",
                    notes=["Sales skipped: nothing in stock to sell"],
                )

        conflicts = self.detect_conflicts(results, context)
        resolutions = (
            self.resolve_conflicts(conflicts, results, context) if conflicts else []
        )
        actions = [a for r in results.values() if r.success for a in r.actions]
        failed = [n for n, r in results.items() if not r.success]
        return AgentResult(
            agent=self.name,
            success=bool(results) and not all(not r.success for r in results.values()),
            output={
                "results": {n: r.to_dict() for n, r in results.items()},
                "stock_sufficient": stock_ok,
                "conflicts": conflicts,
                "resolutions": resolutions,
                "failed_agents": failed,
                "parallel_agents": parallel,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            },
            actions=actions,
            notes=[n for r in results.values() for n in r.notes],
        )
