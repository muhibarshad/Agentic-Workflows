"""
Seed demo businesses for AetherOS (idempotent, offline).

    .venv/bin/python -m scripts.seed_business            # all three
    .venv/bin/python -m scripts.seed_business glow       # just one

Creates an owner user per business (password: DemoPass123!), runs the
6-step onboarding wizard through the real services, adds knowledge,
customers, leads and support tickets, and generates the blueprint.
"""

from __future__ import annotations

import asyncio
import sys
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.database import AsyncSessionLocal
from app.models import User, Workspace
from app.schemas.business import WorkspaceCreateRequest
from app.schemas.customer import CustomerCreate
from app.schemas.knowledge import KnowledgeCreate
from app.schemas.lead import LeadCreate
from app.schemas.onboarding import (
    CustomersStep,
    GoalsStep,
    IdentityStep,
    IntegrationsStep,
    PoliciesStep,
    ProductsStep,
)
from app.schemas.support import TicketCreate
from app.services.business_service import BusinessService
from app.services.customer_service import CustomerService
from app.services.knowledge_service import KnowledgeService
from app.services.lead_service import LeadService
from app.services.onboarding_service import OnboardingService
from app.services.support_service import SupportService

PASSWORD = "DemoPass123!"

BUSINESSES = {
    "glow": {
        "email": "owner@glowskincare.demo",
        "slug": "glowskincare",
        "identity": dict(business_name="GlowSkincare", industry="beauty", city="Lahore",
                         country="Pakistan", currency="PKR", timezone="Asia/Karachi",
                         description="D2C skincare brand for Pakistani skin types."),
        "products": [
            dict(name="Vitamin C Serum", sku="GLW-VCS", category="serum", price="2800", cost="950",
                 stock_quantity=240, reorder_level=30),
            dict(name="Hyaluronic Moisturizer", sku="GLW-HYM", category="moisturizer", price="2200",
                 cost="800", stock_quantity=150, reorder_level=25),
            dict(name="Sunscreen SPF 50", sku="GLW-SPF", category="sunscreen", price="1800", cost="700",
                 stock_quantity=12, reorder_level=40),
            dict(name="Niacinamide Toner", sku="GLW-NIA", category="toner", price="1600", cost="520",
                 stock_quantity=90, reorder_level=20),
        ],
        "segments": [
            dict(name="Young Professionals", geography="Lahore", age_range="24-34", language="English/Urdu",
                 preferred_channels=["instagram", "whatsapp"], pain_points=["dull skin", "no time"]),
            dict(name="University Students", geography="Lahore, Islamabad", age_range="18-24",
                 language="Urdu", preferred_channels=["tiktok", "instagram"], pain_points=["acne", "budget"]),
        ],
        "policies": dict(refund_policy="Unopened items can be returned within 7 days of delivery.",
                         refund_window_days=7, max_discount_percent=20, communication_tone="friendly",
                         shipping_policy="Delivery across Pakistan in 3-5 working days. COD available."),
        "goals": dict(monthly_revenue_target=Decimal("1500000"), primary_goals=["Grow online sales"]),
        "knowledge": [
            ("Refund policy", "policy", "Unopened items can be returned within 7 days of delivery for a full "
             "refund. Opened products cannot be returned unless they arrived damaged."),
            ("Shipping FAQ", "faq", "We deliver across Pakistan in 3-5 working days. Cash on delivery is "
             "available. Shipping is free on orders above Rs 3000."),
            ("Serum usage", "faq", "Apply 3-4 drops of Vitamin C Serum on clean skin every morning, then "
             "moisturizer and sunscreen."),
        ],
        "customers": [("Ayesha Khan", "ayesha@example.com", "Lahore", "18500", 6),
                      ("Hira Shah", "hira@example.com", "Islamabad", "4200", 2)],
        "leads": [dict(full_name="BeautyHub Salons", email="procurement@beautyhub.example", company="BeautyHub",
                       message="Need 200 units of serum for our salons, urgent wholesale quote",
                       budget=Decimal("500000"), is_decision_maker=True, timeline_days=5, source="website")],
        "tickets": [dict(customer_name="Sara", customer_email="sara@example.com", subject="Order status",
                         message="Where is my order? It has been 5 days."),
                    dict(customer_name="Bilal", subject="Refund", message="I want a refund, the serum broke my skin out.")],
    },
    "techfix": {
        "email": "owner@techfix.demo",
        "slug": "techfix",
        "identity": dict(business_name="TechFix", industry="services", city="Karachi", country="Pakistan",
                         currency="PKR", business_model="b2c",
                         description="Phone and laptop repair with doorstep pickup."),
        "products": [
            dict(name="Screen Replacement", sku="TF-SCR", category="repair", price="8500", cost="5200",
                 stock_quantity=60, reorder_level=10),
            dict(name="Battery Replacement", sku="TF-BAT", category="repair", price="4500", cost="2600",
                 stock_quantity=80, reorder_level=15),
            dict(name="Laptop Tune-up", sku="TF-TUNE", category="service", price="3000", cost="600",
                 stock_quantity=999, reorder_level=0),
        ],
        "segments": [dict(name="Students", geography="Karachi", preferred_channels=["instagram", "whatsapp"]),
                     dict(name="SME Offices", geography="Karachi", preferred_channels=["email", "linkedin"])],
        "policies": dict(refund_policy="30-day warranty on all repairs.", max_discount_percent=15,
                         communication_tone="professional"),
        "goals": dict(monthly_revenue_target=Decimal("800000"), primary_goals=["More B2B contracts"]),
        "knowledge": [("Warranty", "policy", "All repairs carry a 30-day warranty covering parts and labour.")],
        "customers": [("Usman Ali", "usman@example.com", "Karachi", "12000", 3)],
        "leads": [dict(full_name="Office Ops Manager", email="ops@acme.example", company="Acme Pvt Ltd",
                       message="Quote for annual maintenance of 40 laptops", budget=Decimal("300000"),
                       is_decision_maker=True, timeline_days=14, source="referral")],
        "tickets": [dict(customer_name="Zain", subject="Repair delayed", message="My phone repair is late, when will it be ready?")],
    },
    "organic": {
        "email": "owner@organicbazaar.demo",
        "slug": "organicbazaar",
        "identity": dict(business_name="OrganicBazaar", industry="food", city="Islamabad", country="Pakistan",
                         currency="PKR", description="Farm-fresh organic groceries delivered weekly."),
        "products": [
            dict(name="Organic Honey 500g", sku="OB-HNY", category="pantry", price="1900", cost="1100",
                 stock_quantity=70, reorder_level=20),
            dict(name="Desi Ghee 1kg", sku="OB-GHE", category="dairy", price="3200", cost="2300",
                 stock_quantity=8, reorder_level=15),
            dict(name="Veggie Box (weekly)", sku="OB-VEG", category="subscription", price="2500", cost="1500",
                 stock_quantity=120, reorder_level=30),
        ],
        "segments": [dict(name="Health-conscious Families", geography="Islamabad, Rawalpindi",
                          preferred_channels=["facebook", "whatsapp"])],
        "policies": dict(refund_policy="Replace any spoiled item within 24 hours of delivery.",
                         max_discount_percent=10, communication_tone="warm"),
        "goals": dict(monthly_revenue_target=Decimal("600000"), primary_goals=["Grow subscriptions"]),
        "knowledge": [("Delivery days", "faq", "We deliver every Tuesday and Friday across Islamabad and Rawalpindi.")],
        "customers": [("Mariam", "mariam@example.com", "Islamabad", "26000", 14)],
        "leads": [],
        "tickets": [dict(customer_name="Kamran", subject="Spoiled item", message="The milk was spoiled, very disappointed.")],
    },
}


async def seed_one(key: str) -> None:
    data = BUSINESSES[key]
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == data["email"]))).scalar_one_or_none()
        if user is None:
            user = User(full_name=f"{data['identity']['business_name']} Owner", email=data["email"],
                        password_hash=hash_password(PASSWORD))
            db.add(user)
            await db.commit()
            await db.refresh(user)
        if user.workspace_id is None:
            existing = (await db.execute(select(Workspace).where(Workspace.slug == data["slug"]))).scalar_one_or_none()
            if existing is not None:
                print(f"  ! slug '{data['slug']}' taken by another owner — skipping {key}")
                return
            await BusinessService(db).create_workspace(
                WorkspaceCreateRequest(name=data["identity"]["business_name"], slug=data["slug"]), user)
            await db.refresh(user)
        ws = user.workspace_id

        onboarding = OnboardingService(db, ws)
        status = await onboarding.status()
        if status.completed:
            print(f"  = {key}: already onboarded (workspace {ws})")
            return
        await onboarding.save_step("identity", IdentityStep(**data["identity"]))
        await onboarding.save_step("products", ProductsStep(products=data["products"]))
        await onboarding.save_step("customers", CustomersStep(segments=data["segments"],
                                                             geography=[data["identity"]["city"]]))
        await onboarding.save_step("policies", PoliciesStep(**data["policies"]))
        await onboarding.save_step("integrations", IntegrationsStep())
        await onboarding.save_step("goals", GoalsStep(**data["goals"]))

        for title, kind, content in data["knowledge"]:
            await KnowledgeService(db, ws).create(KnowledgeCreate(title=title, source_type=kind, content=content))
        for name, email, city, ltv, orders in data["customers"]:
            await CustomerService(db, ws).create_customer(CustomerCreate(
                full_name=name, email=email, city=city, lifetime_value=Decimal(ltv), total_orders=orders))
        for lead in data["leads"]:
            await LeadService(db, ws).create(LeadCreate(**lead), user.id)
        for ticket in data["tickets"]:
            await SupportService(db, ws).create(TicketCreate(**ticket), user.id)
        blueprint = await onboarding.generate_blueprint()
        print(f"  + {key}: workspace {ws}, readiness {blueprint['readiness_score']}% — login {data['email']} / {PASSWORD}")


async def main(keys: list[str]) -> None:
    for key in keys or list(BUSINESSES):
        await seed_one(key)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
