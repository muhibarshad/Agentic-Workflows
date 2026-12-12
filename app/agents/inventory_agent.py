"""Inventory agent (Phase 5): product lookup, stock sufficiency, margin validation."""

from __future__ import annotations

import math

from app.agents.base import AgentResult, BaseAgent


def select_products(task: dict, context) -> list[dict]:
    ids = set(map(str, task.get("product_ids") or []))
    if ids:
        return [p for p in context.products if p["id"] in ids]
    in_stock = [p for p in context.products if p.get("stock_quantity", 0) > 0]
    pool = in_stock or list(context.products)
    return sorted(pool, key=lambda p: p.get("margin_percent", 0), reverse=True)[:3]


class InventoryAgent(BaseAgent):
    name = "inventory"
    description = "Product lookup, stock checks, margin validation and restock advice."
    department = "inventory"
    allowed_tools = frozenset(
        {"list_products", "get_product", "check_inventory", "get_pricing_policy"}
    )

    async def run(self, task, context):
        products = select_products(task, context)
        budget = float(task.get("budget") or 0)
        report = []
        for p in products:
            price = max(float(p.get("price") or 0), 1.0)
            # Expected orders: budget spread over products at a CPA ~= 35% of price.
            expected = (
                math.ceil((budget / max(len(products), 1)) / (price * 0.35))
                if budget
                else 0
            )
            stock = int(p.get("stock_quantity") or 0)
            margin = float(p.get("margin_percent") or 0)
            report.append(
                {
                    "product_id": p["id"],
                    "name": p["name"],
                    "stock": stock,
                    "expected_demand": expected,
                    "sufficient": stock >= expected and stock > 0,
                    "margin_percent": margin,
                    "max_safe_discount_percent": max(0.0, round(margin - 15, 1)),
                    "low_stock": stock <= int(p.get("reorder_level") or 0),
                    "restock_suggestion": max(
                        0, expected - stock + int(p.get("reorder_level") or 0)
                    ),
                }
            )
        insufficient = [r["name"] for r in report if not r["sufficient"]]
        notes = []
        if insufficient:
            notes.append(f"Insufficient stock for: {', '.join(insufficient)}")
        if not products:
            notes.append("No products in catalog")
        return AgentResult(
            agent=self.name,
            success=bool(products),
            output={
                "products": report,
                "stock_sufficient": bool(report) and not insufficient,
                "sellable_product_ids": [
                    r["product_id"] for r in report if r["stock"] > 0
                ],
                "min_margin_percent": min(
                    (r["margin_percent"] for r in report), default=0
                ),
            },
            notes=notes,
            error=None if products else "no_products",
        )
