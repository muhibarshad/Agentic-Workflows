"""
Onboarding agent (Phase 2): checks completeness of the 6-step wizard,
identifies gaps, and generates the Business Operating Blueprint — the
"source of truth" every other agent reads.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.agents.base import AgentContext, AgentResult, BaseAgent

STEP_NAMES = ["identity", "products", "customers", "policies", "integrations", "goals"]

INDUSTRY_DEPARTMENTS = {
    "ecommerce": ["marketing", "sales", "support", "inventory", "analytics"],
    "retail": ["marketing", "sales", "support", "inventory", "analytics"],
    "food_and_beverage": ["marketing", "sales", "support", "inventory", "analytics"],
    "manufacturing": ["sales", "inventory", "analytics", "support"],
    "services": ["marketing", "sales", "support", "analytics"],
    "healthcare": ["marketing", "support", "analytics"],
    "beauty": ["marketing", "sales", "support", "inventory", "analytics"],
}


def _has(value) -> bool:
    return value not in (None, "", [], {}, 0)


class OnboardingAgent(BaseAgent):
    name = "onboarding"
    description = (
        "Collects business info, identifies gaps, generates the operating blueprint."
    )
    department = "core"
    allowed_tools = frozenset(
        {"get_business_profile", "list_products", "get_customer_segments"}
    )

    def step_status(self, context: AgentContext) -> dict[str, bool]:
        b = context.business
        return {
            "identity": all(
                _has(b.get(k)) for k in ("business_name", "industry", "currency")
            )
            and b.get("industry") != "other",
            "products": len(context.products) > 0,
            "customers": len(context.segments) > 0 or _has(b.get("target_market")),
            "policies": _has(b.get("policies")),
            "integrations": _has(b.get("integrations")),
            "goals": _has(b.get("goals")),
        }

    def missing_information(self, context: AgentContext) -> list[str]:
        b = context.business
        missing: list[str] = []
        status = self.step_status(context)
        for step, done in status.items():
            if not done:
                missing.append(f"step:{step}")
        if not _has(b.get("city")):
            missing.append("location")
        if not _has(b.get("website")):
            missing.append("website")
        for p in context.products:
            if not _has(p.get("cost")) or float(p.get("cost") or 0) == 0:
                missing.append(f"product_cost:{p.get('name')}")
        policies = b.get("policies") or {}
        if not _has(policies.get("refund_policy")):
            missing.append("refund_policy")
        goals = b.get("goals") or {}
        if not _has(goals.get("monthly_revenue_target")):
            missing.append("revenue_target")
        if not _has(goals.get("monthly_marketing_budget")):
            missing.append("marketing_budget")
        kinds = {k.get("source_type") for k in context.knowledge}
        if "brand_voice" not in kinds:
            missing.append("brand_voice_guidelines")
        if "faq" not in kinds:
            missing.append("faq_document")
        target_market = (
            b.get("target_market") if isinstance(b.get("target_market"), dict) else {}
        )
        if not _has(target_market.get("competitors")):
            missing.append("competitor_analysis")
        return missing

    async def run(self, task, context):
        status = self.step_status(context)
        missing = self.missing_information(context)
        blueprint = self.generate_blueprint(context, status, missing)
        return AgentResult(
            agent=self.name,
            output={
                "steps": status,
                "missing_information": missing,
                "blueprint": blueprint,
            },
            confidence=blueprint["readiness_score"] / 100,
        )

    def generate_blueprint(
        self, context: AgentContext, status: dict, missing: list[str]
    ) -> dict:
        b = context.business
        industry = (b.get("industry") or "other").lower()
        departments = INDUSTRY_DEPARTMENTS.get(
            industry, ["marketing", "sales", "support", "analytics"]
        )
        if (
            context.products
            and "inventory" not in departments
            and any(int(p.get("stock_quantity") or 0) > 0 for p in context.products)
        ):
            departments = [*departments, "inventory"]

        integrations = b.get("integrations") or {}
        goals = b.get("goals") or {}
        policies = b.get("policies") or {}

        recommended_agents = ["planner", "supervisor", "quality"]
        recommended_agents += [
            d
            for d in departments
            if d in {"marketing", "sales", "support", "inventory", "analytics"}
        ]

        workflows = []
        if context.products:
            workflows.append("sell_products")
        if "sales" in departments:
            workflows.append("lead_to_sale")
        if "support" in departments:
            workflows.append("support_resolution")
        workflows.append("executive_report")

        required_integrations = []
        if "marketing" in departments or "sales" in departments:
            required_integrations.append("email")
        if "sales" in departments:
            required_integrations.append("crm")
        if b.get("business_model") in ("d2c", "hybrid") and context.products:
            required_integrations.append("ecommerce")
        if "support" in departments:
            required_integrations.append("messaging")

        kpis = ["workflow_completion_rate", "cost_per_run"]
        if "sales" in departments:
            kpis += ["lead_response_time", "lead_conversion_rate", "hot_lead_ratio"]
        if "marketing" in departments:
            kpis += ["campaign_roi", "cost_per_lead"]
        if "support" in departments:
            kpis += ["support_first_response_time", "support_auto_resolution_rate"]
        if "inventory" in departments:
            kpis += ["stockout_rate", "gross_margin_percent"]
        if goals.get("monthly_revenue_target"):
            kpis.append("revenue_vs_target")

        policy_list = [
            {"name": k, "value": v}
            for k, v in policies.items()
            if v not in (None, "", [])
        ]
        products = [
            {
                "name": p.get("name"),
                "sku": p.get("sku"),
                "price": p.get("price"),
                "margin_percent": p.get("margin_percent"),
                "stock_quantity": p.get("stock_quantity"),
            }
            for p in context.products
        ]
        segments = [
            {
                "name": s.get("name"),
                "geography": s.get("geography"),
                "preferred_channels": s.get("preferred_channels", []),
            }
            for s in context.segments
        ]
        done = sum(1 for v in status.values() if v)
        readiness = int(round(done / len(status) * 80 + max(0, 20 - 2 * len(missing))))
        readiness = max(0, min(100, readiness))

        return {
            "business_profile": {
                "name": b.get("business_name"),
                "industry": industry,
                "business_model": b.get("business_model"),
                "location": ", ".join(
                    x for x in [b.get("city"), b.get("country")] if x
                ),
                "currency": b.get("currency"),
            },
            "departments_enabled": departments,
            "products": products,
            "customer_segments": segments,
            "policies": policy_list,
            "recommended_agents": list(dict.fromkeys(recommended_agents)),
            "recommended_workflows": workflows,
            "required_integrations": [
                i
                for i in required_integrations
                if not (integrations.get(i) or {}).get("enabled")
            ]
            or required_integrations,
            "kpis": kpis,
            "missing_information": missing,
            "readiness_score": readiness,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
