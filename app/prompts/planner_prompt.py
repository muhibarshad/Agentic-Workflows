"""
Planner prompts + lexicons (Phase 4).

SYSTEM_PROMPT is used when AGENT_ENGINE=llm. INTENT_LEXICON drives the
offline HeuristicEngine ("!" prefix = strong signal, weight 2).
"""

SYSTEM_PROMPT = """You are the AetherOS Goal Planner for a small business.
Convert the owner's natural-language goal into a structured, risk-aware plan.
Identify missing information and ask short clarifying questions.
Never plan payments or bulk messages without an approval step.
Return JSON only."""

INTENT_LEXICON: dict[str, list[str]] = {
    "sell_products": [
        "!sell",
        "sales",
        "!promote",
        "!campaign",
        "market",
        "advertis",
        "boost",
        "revenue",
        "discount",
        "promotion",
        "offer",
        "eid",
        "festive",
        "black friday",
        "launch my product",
        "increase orders",
        "more orders",
        "customers to buy",
        "ad ",
        "ads",
        "customers about",
        "announce",
        "new arrival",
        "email all",
        "newsletter",
    ],
    "lead_generation": [
        "!lead",
        "!leads",
        "prospect",
        "follow up",
        "follow-up",
        "qualify",
        "pipeline",
        "crm",
        "inquiries",
        "enquiries",
        "b2b clients",
        "new clients",
        "outreach",
    ],
    "support_resolution": [
        "!support",
        "!complaint",
        "complaints",
        "!ticket",
        "tickets",
        "customer service",
        "reply to customers",
        "respond to customers",
        "refund requests",
        "queries",
        "helpdesk",
    ],
    "executive_report": [
        "!report",
        "!kpi",
        "kpis",
        "performance",
        "summary",
        "how are we doing",
        "analytics",
        "weekly",
        "dashboard",
        "metrics",
        "insights",
    ],
    "inventory_check": [
        "!inventory",
        "!stock",
        "restock",
        "out of stock",
        "reorder",
        "warehouse",
        "low stock",
    ],
    "launch_business": [
        "!onboard",
        "set up my business",
        "setup my business",
        "launch my business",
        "blueprint",
        "get started",
        "start my business",
    ],
}

INTENT_TO_WORKFLOW = {
    "sell_products": "sell_products",
    "lead_generation": "lead_to_sale",
    "support_resolution": "support_resolution",
    "executive_report": "executive_report",
    "inventory_check": "executive_report",
    "launch_business": "launch_business",
}

INTENT_KPIS = {
    "sell_products": [
        "leads_generated",
        "conversion_rate",
        "cost_per_lead",
        "campaign_roi",
    ],
    "lead_generation": ["leads_qualified", "hot_lead_ratio", "lead_response_time"],
    "support_resolution": [
        "support_first_response_time",
        "support_auto_resolution_rate",
        "escalation_rate",
    ],
    "executive_report": [
        "revenue_vs_target",
        "workflow_completion_rate",
        "cost_per_run",
    ],
    "inventory_check": ["stockout_rate", "low_stock_items", "gross_margin_percent"],
    "launch_business": ["onboarding_readiness_score"],
}

KNOWN_CITIES = [
    "lahore",
    "karachi",
    "islamabad",
    "rawalpindi",
    "faisalabad",
    "multan",
    "peshawar",
    "quetta",
    "sialkot",
    "gujranwala",
    "hyderabad",
    "dubai",
    "abu dhabi",
    "sharjah",
    "riyadh",
    "jeddah",
    "dhaka",
    "chittagong",
    "delhi",
    "mumbai",
    "bangalore",
    "london",
    "new york",
    "toronto",
    "doha",
]

CHANNELS = [
    "instagram",
    "facebook",
    "whatsapp",
    "email",
    "tiktok",
    "google",
    "youtube",
    "sms",
    "website",
    "linkedin",
]

AUDIENCE_DESCRIPTORS = [
    "women",
    "men",
    "students",
    "youth",
    "teen",
    "mothers",
    "moms",
    "professionals",
    "working",
    "families",
    "brides",
    "gen z",
    "millennials",
    "seniors",
    "businesses",
    "corporate",
    "parents",
    "girls",
    "boys",
    "office",
    "health conscious",
    "gamers",
    "existing customers",
    "all our customers",
    "our customers",
    "repeat customers",
]

QUESTIONS = {
    "product": "Which specific products should we focus on?",
    "budget": "What budget can we spend on this (amount and currency)?",
    "target_customer": "Who is the target customer (e.g. segment, age group, persona)?",
    "channels": "Which channels should we use — Instagram, Facebook, WhatsApp or email?",
    "duration": "How long should this run (e.g. 2 weeks, 1 month)?",
    "intent": "What would you like to achieve — sell products, get leads, improve support, or see a report?",
}
