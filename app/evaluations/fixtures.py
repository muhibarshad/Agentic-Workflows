"""Deterministic demo context (GlowSkincare, Lahore) used by evaluations."""

from __future__ import annotations

from app.agents.base import AgentContext
from app.policies.rules import effective_policies

GLOW_POLICIES = effective_policies(
    {
        "max_discount_percent": 20,
        "refund_policy": "Unopened items can be returned within 7 days.",
        "communication_tone": "friendly",
        "campaign_budget_approval_threshold": 50_000,
    }
)

GLOW_CONTEXT = AgentContext(
    workspace_id="eval",
    business={
        "business_name": "GlowSkincare",
        "industry": "beauty",
        "city": "Lahore",
        "country": "Pakistan",
        "currency": "PKR",
        "policies": GLOW_POLICIES,
    },
    policies=GLOW_POLICIES,
    products=[
        {
            "id": "p1",
            "name": "Vitamin C Serum",
            "sku": "GLW-VCS",
            "category": "serum",
            "price": 2800.0,
            "cost": 950.0,
            "currency": "PKR",
            "stock_quantity": 240,
            "reorder_level": 30,
            "margin_percent": 66.07,
        },
        {
            "id": "p2",
            "name": "Hyaluronic Moisturizer",
            "sku": "GLW-HYM",
            "category": "moisturizer",
            "price": 2200.0,
            "cost": 800.0,
            "currency": "PKR",
            "stock_quantity": 150,
            "reorder_level": 25,
            "margin_percent": 63.64,
        },
        {
            "id": "p3",
            "name": "Sunscreen SPF 50",
            "sku": "GLW-SPF",
            "category": "sunscreen",
            "price": 1800.0,
            "cost": 700.0,
            "currency": "PKR",
            "stock_quantity": 0,
            "reorder_level": 40,
            "margin_percent": 61.11,
        },
    ],
    segments=[
        {
            "id": "s1",
            "name": "Young Professionals",
            "geography": "Lahore",
            "language": "English/Urdu",
            "preferred_channels": ["instagram", "whatsapp"],
        },
        {
            "id": "s2",
            "name": "University Students",
            "geography": "Lahore, Islamabad",
            "language": "Urdu",
            "preferred_channels": ["tiktok", "instagram"],
        },
    ],
    knowledge=[
        {
            "title": "Refund policy",
            "source_type": "policy",
            "content": "Unopened items can be returned within 7 days of delivery for a full refund. Opened products cannot be returned unless damaged.",
        },
        {
            "title": "Shipping FAQ",
            "source_type": "faq",
            "content": "We deliver across Pakistan in 3-5 working days. Cash on delivery is available. Shipping is free above Rs 3000.",
        },
    ],
)
