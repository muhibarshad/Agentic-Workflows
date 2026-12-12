"""Business Data tools — READ_ONLY, never require approval."""

from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.mcp.business_data.schemas import (
    CheckInventoryArgs,
    GetProductArgs,
    ListLeadsArgs,
    ListProductsArgs,
    NoArgs,
    SearchKnowledgeArgs,
)
from app.memory.context_assembler import (
    product_to_dict,
    profile_to_dict,
    segment_to_dict,
)
from app.policies.rules import effective_policies
from app.repositories.business_repository import BusinessRepository
from app.repositories.domain import (
    CustomerSegmentRepository,
    LeadRepository,
    ProductRepository,
)
from app.services.knowledge_service import KnowledgeService
from app.tools.registry import ToolCategory, ToolContext, tool

SERVER = "business_data"
RO = ToolCategory.READ_ONLY


@tool(
    "get_business_profile",
    "Get the business profile, location, currency and goals.",
    SERVER,
    RO,
    NoArgs,
)
async def get_business_profile(ctx: ToolContext, args: NoArgs) -> dict:
    profile = await BusinessRepository(ctx.db).get_by_workspace_id(ctx.workspace_id)
    if profile is None:
        raise NotFoundError("No business profile")
    data = profile_to_dict(profile)
    data.pop("integrations", None)
    return data


@tool(
    "list_products",
    "List catalog products with price, margin and stock.",
    SERVER,
    RO,
    ListProductsArgs,
)
async def list_products(ctx: ToolContext, args: ListProductsArgs) -> dict:
    items = await ProductRepository(ctx.db, ctx.workspace_id).search(
        args.query, args.active_only, args.limit
    )
    return {"products": [product_to_dict(p) for p in items], "count": len(items)}


@tool("get_product", "Get one product by id.", SERVER, RO, GetProductArgs)
async def get_product(ctx: ToolContext, args: GetProductArgs) -> dict:
    product = await ProductRepository(ctx.db, ctx.workspace_id).get(args.product_id)
    if product is None:
        raise NotFoundError("Product not found")
    return product_to_dict(product)


@tool(
    "check_inventory",
    "Check whether requested quantities are in stock.",
    SERVER,
    RO,
    CheckInventoryArgs,
)
async def check_inventory(ctx: ToolContext, args: CheckInventoryArgs) -> dict:
    repo = ProductRepository(ctx.db, ctx.workspace_id)
    items = []
    for item in args.items:
        product = await repo.get(item.product_id)
        if product is None:
            raise NotFoundError(f"Product {item.product_id} not found")
        remaining = product.stock_quantity - item.quantity
        items.append(
            {
                "product_id": str(product.id),
                "name": product.name,
                "requested": item.quantity,
                "available": product.stock_quantity,
                "sufficient": remaining >= 0,
                "low_stock_after": remaining <= product.reorder_level,
            }
        )
    return {"all_sufficient": all(i["sufficient"] for i in items), "items": items}


@tool(
    "get_pricing_policy",
    "Get discount limits, approval thresholds and product pricing.",
    SERVER,
    RO,
    NoArgs,
)
async def get_pricing_policy(ctx: ToolContext, args: NoArgs) -> dict:
    profile = await BusinessRepository(ctx.db).get_by_workspace_id(ctx.workspace_id)
    pol = effective_policies(profile.policies if profile else None)
    products = await ProductRepository(ctx.db, ctx.workspace_id).search(
        active_only=True, limit=200
    )
    return {
        "currency": profile.currency if profile else "USD",
        "max_discount_percent": pol["max_discount_percent"],
        "hard_max_discount_percent": pol["hard_max_discount_percent"],
        "campaign_budget_approval_threshold": pol["campaign_budget_approval_threshold"],
        "products": [
            {
                "name": p.name,
                "price": float(p.price),
                "margin_percent": p.margin_percent,
                "max_safe_discount_percent": max(
                    0.0, min(pol["max_discount_percent"], p.margin_percent - 5)
                ),
            }
            for p in products
        ],
    }


@tool("get_customer_segments", "List customer segments / personas.", SERVER, RO, NoArgs)
async def get_customer_segments(ctx: ToolContext, args: NoArgs) -> dict:
    segs = await CustomerSegmentRepository(ctx.db, ctx.workspace_id).list(limit=100)
    return {"segments": [segment_to_dict(s) for s in segs]}


@tool(
    "search_knowledge",
    "Search the business knowledge base (policies, FAQs, brand voice).",
    SERVER,
    RO,
    SearchKnowledgeArgs,
)
async def search_knowledge(ctx: ToolContext, args: SearchKnowledgeArgs) -> dict:
    hits = await KnowledgeService(ctx.db, ctx.workspace_id).search(
        args.query, args.top_k
    )
    return {"hits": [h.model_dump(mode="json") for h in hits]}


@tool("list_leads", "List CRM leads, optionally filtered.", SERVER, RO, ListLeadsArgs)
async def list_leads(ctx: ToolContext, args: ListLeadsArgs) -> dict:
    leads = await LeadRepository(ctx.db, ctx.workspace_id).list(
        limit=args.limit, status=args.status, qualification=args.qualification
    )
    return {
        "leads": [
            {
                "id": str(lead.id),
                "full_name": lead.full_name,
                "status": lead.status,
                "qualification": lead.qualification,
                "score": lead.score,
            }
            for lead in leads
        ]
    }


@tool(
    "generate_kpi_report",
    "Compute current business KPIs and anomalies.",
    SERVER,
    RO,
    NoArgs,
)
async def generate_kpi_report(ctx: ToolContext, args: NoArgs) -> dict:
    from app.services.analytics_service import AnalyticsService

    return await AnalyticsService(ctx.db, ctx.workspace_id).report(persist=False)
