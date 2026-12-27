"""
Marketing agent (Phase 5): audience selection, channel mix, budget split,
policy-safe discount and per-channel content. Can delegate the concept to an
external A2A marketing agent (Phase 12) and falls back locally if it fails.
"""

from __future__ import annotations

import re

from app.agents.base import AgentResult, BaseAgent
from app.agents.inventory_agent import select_products
from app.core.logging import get_logger
from app.prompts.marketing_prompt import (
    CHANNEL_TEMPLATES,
    CHANNEL_WEIGHTS,
    DEFAULT_CHANNELS_BY_INDUSTRY,
    TONE_OPENERS,
)

logger = get_logger(__name__)


def pick_segment(task: dict, context) -> dict | None:
    wanted = (task.get("target_segment") or "").lower()
    if wanted:
        for s in context.segments:
            if s["name"].lower() == wanted:
                return s
    location = (task.get("location") or "").lower()
    if location:
        for s in context.segments:
            if location in (s.get("geography") or "").lower():
                return s
    return context.segments[0] if context.segments else None


def split_budget(budget: float, channels: list[str]) -> dict[str, float]:
    weights = {c: CHANNEL_WEIGHTS.get(c, 0.1) for c in channels}
    total = sum(weights.values()) or 1
    split = {c: round(budget * w / total, 2) for c, w in weights.items()}
    if channels:  # absorb rounding so the split sums exactly to the budget
        diff = round(budget - sum(split.values()), 2)
        split[channels[0]] = round(split[channels[0]] + diff, 2)
    return split


class MarketingAgent(BaseAgent):
    name = "marketing"
    description = (
        "Campaign concepts, audience research, channel content and positioning."
    )
    department = "marketing"
    allowed_tools = frozenset(
        {
            "get_customer_segments",
            "list_products",
            "get_pricing_policy",
            "search_knowledge",
            "create_campaign_draft",
            "publish_campaign",
            "send_bulk_email",
        }
    )

    async def run(self, task, context):
        external = await self._try_external(task, context)
        products = [
            p for p in select_products(task, context) if p.get("stock_quantity", 0) > 0
        ] or select_products(task, context)
        segment = pick_segment(task, context)
        industry = (context.business.get("industry") or "ecommerce").lower()
        channels = (
            task.get("channels")
            or (segment or {}).get("preferred_channels")
            or DEFAULT_CHANNELS_BY_INDUSTRY.get(
                industry, ["instagram", "facebook", "whatsapp"]
            )
        )
        channels = [c for c in channels if c in CHANNEL_TEMPLATES] or ["instagram"]
        budget = float(task.get("budget") or 0)
        location = task.get("location") or context.business.get("city") or "your city"
        max_disc = float(context.policies.get("max_discount_percent", 20))
        min_margin = min(
            (float(p.get("margin_percent") or 0) for p in products), default=0
        )
        if task.get("discount_percent") is not None:
            discount = float(task["discount_percent"])
        else:
            discount = float(max(0, min(max_disc, (min_margin - 15)) // 5 * 5))
        audience = (
            (segment or {}).get("name") or task.get("target_customer") or "friends"
        )
        tone = context.policies.get("communication_tone", "friendly")
        if tone not in TONE_OPENERS:
            tone = "friendly"
        names = [p["name"] for p in products] or ["our products"]
        product_line = (
            names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
        )
        offer_line = (
            f"Enjoy {discount:g}% off for a limited time."
            if discount
            else "Available now."
        )
        hashtag = re.sub(r"[^A-Za-z0-9]", "", context.business_name) or "shop"

        variables = {
            "opener": "",
            "audience": audience,
            "product_line": product_line,
            "location": location,
            "offer_line": offer_line,
            "business": context.business_name,
            "hashtag": hashtag,
            "offer_subject": (
                f"{discount:g}% off {names[0]}" if discount else f"New: {names[0]}"
            ),
        }
        opener = (await self.engine.generate(TONE_OPENERS[tone], variables)).text
        variables["opener"] = opener
        content: dict[str, str] = {}
        usages = []
        for channel in channels:
            gen = await self.engine.generate(
                CHANNEL_TEMPLATES[channel],
                variables,
                instructions="Write channel-native marketing copy.",
            )
            content[channel] = gen.text
            usages.append(gen.usage)
        if external:
            content["external_concept"] = external.get("concept", "")

        duration = int(task.get("duration_days") or 14)
        campaign_args = {
            "name": f"{context.business_name} — {location} {names[0]} campaign"[:255],
            "objective": task.get("objective")
            or f"Drive sales of {product_line} in {location}",
            "channels": channels,
            "product_ids": [p["id"] for p in products],
            "target_segment": (segment or {}).get("name")
            or task.get("target_customer"),
            "target_location": location,
            "budget": budget,
            "discount_percent": discount,
            "content": content,
        }
        output = {
            "campaign": campaign_args,
            "audience": segment,
            "channels": channels,
            "budget_split": split_budget(budget, channels),
            "duration_days": duration,
            "discount_percent": discount,
            "positioning": f"{product_line} for {audience} in {location}",
            "source": "external_a2a" if external else "local",
        }
        actions = [
            self.propose(
                "create_campaign_draft",
                campaign_args,
                "Persist the campaign concept as a draft for review",
            )
        ]
        notes = []
        if (
            external is None
            and context.external_agents
            and any(
                "campaign_concept" in (a.get("skills") or [])
                for a in context.external_agents
            )
        ):
            notes.append("External marketing agent unavailable — used local fallback")
        return AgentResult(
            agent=self.name,
            output=output,
            actions=actions,
            usage=usages,
            confidence=0.8 if segment else 0.6,
            notes=notes,
        )

    async def _try_external(self, task, context) -> dict | None:
        candidates = [
            a
            for a in context.external_agents
            if "campaign_concept" in (a.get("skills") or [])
        ]
        if not candidates:
            return None
        from app.a2a.adapter import A2AClient, A2AError

        agent = candidates[0]
        try:
            client = A2AClient.from_registry_entry(agent)
            return await client.run_skill(
                "campaign_concept",
                {
                    "business_name": context.business_name,
                    "products": [p["name"] for p in select_products(task, context)],
                    "location": task.get("location"),
                    "budget": task.get("budget"),
                    "audience": task.get("target_customer")
                    or task.get("target_segment"),
                },
            )
        except A2AError as exc:
            logger.warning(f"External agent {agent.get('name')} failed: {exc}")
            return None
